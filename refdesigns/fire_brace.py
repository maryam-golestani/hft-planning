"""Hybrid fire run where the two storey-1 braces framing into C3's top are in the fire compartment too.

The numerical substructure is split in two:
  * K_rest: the building with C3 AND the two heated braces removed (linear spring, as in Masoud's model), and
  * the two heated braces, modelled explicitly in the 2D OpenSees model of the test: pinned HSS fibre members
    (Steel01Thermal, EN 1993-1-2 properties, L/1000 bow) from the outer foundation points up to C3's top. They heat with
    their own temperature history (board-protected HSS, same gypsum layers as C3), so they expand, push on the C3 top
    node, lose stiffness and can buckle and hand their load back to C3.
At t = 0 C3 carries P0 (D + 0.25L + 0.25S) as in the other runs; the braces start with their elastic share.

    python fire_brace.py M_S1V M_E1W          -> out/firebrace_<key>.json
"""
import json, math, sys

import openseespy.opensees as ops
import fire
import run_designs as rd, model
from model import SEC

CU = 3484.0


def brace_data(key):
    rd.load_design(key)
    R = model.build(key, removed=True, cases={'Pc3': 1000.0})
    br = [e for e in R.elems if e['kind'] == 'brace' and e['k'] == 1 and R.c3 in (e['n1'], e['n2'])]
    top = R.nodes[R.c3]; out = []
    for e in br:
        other = R.nodes[e['n1'] if e['n2'] == R.c3 else e['n2']]
        out.append(dict(bid=e['bid'], sec=e['sec'], dx=other[0] - top[0], dy=other[1] - top[1], h=top[2] - other[2], L=e['L']))
    K_all = model.c3_stiffness(key)[0]
    model.BRSKIP[key] = set(model.BRSKIP.get(key, set())) | {b['bid'] for b in out}
    K_rest = model.c3_stiffness(key)[0]
    model.BRSKIP[key] = set()
    return out, K_all, K_rest


def run(key, P0, layers=2, tmax=180.0, unprotected_braces=False):
    braces, K_all, K_rest = brace_data(key)
    L = fire.L; NEL = fire.NEL
    tk = dict(d_p=15.9e-3 * layers, t_delay=12.0 * layers)
    hist = fire.steel_temperature(tmax, **tk)                                     # C3 (W310x97 board box)
    s0 = SEC[braces[0]['sec']]; bb, tt = s0['b'], s0['t']
    ApV_b = 4 * bb / s0['A'] * 1e3                                                # HSS, 4 sides, board box (1/m)
    hb = fire.steel_temperature(tmax, ApV=ApV_b, **tk) if not unprotected_braces else \
        fire.steel_temperature(tmax, ApV=ApV_b, t_falloff=0.0, **tk)
    
    ops.wipe(); ops.model('basic', '-ndm', 2, '-ndf', 3)
    top = fire._geometry()
    ops.uniaxialMaterial('Steel01Thermal', 1, 350.0, 2.0e5, 0.001)
    ops.section('FiberThermal', 1)
    d, b, tf, tw = fire.W310['d'], fire.W310['b'], fire.W310['tf'], fire.W310['tw']
    ops.patch('rect', 1, 20, 1, -b / 2, 0.0, b / 2, tf)
    ops.patch('rect', 1, 20, 1, -b / 2, 0.0, b / 2, tf)
    ops.patch('rect', 1, 2, 1, -tw / 2, 0.0, tw / 2, d - 2 * tf)
    ops.beamIntegration('Legendre', 1, 1, 3)
    for i in range(NEL): ops.element('dispBeamColumnThermal', i + 1, i + 1, i + 2, 1, 1)
    kc = 2.0e5 * fire.W310['A'] / L
    ops.uniaxialMaterial('Elastic', 50, K_rest * 1000.0)
    ops.element('zeroLength', 200, 100, top, '-mat', 50, '-dir', 2)
    # braces: in-plane, geometry kept (horizontal run in the 3D model, storey height scaled to the test length)
    ops.uniaxialMaterial('Steel01Thermal', 2, 350.0, 2.0e5, 0.001)
    ops.section('FiberThermal', 2)
    ops.patch('rect', 2, 2, 1, -bb / 2, -bb / 2, -bb / 2 + tt, bb / 2)      # walls normal to the bending plane
    ops.patch('rect', 2, 2, 1, bb / 2 - tt, -bb / 2, bb / 2, bb / 2)
    ops.patch('rect', 2, 16, 1, -bb / 2 + tt, -tt, bb / 2 - tt, tt)          # the two side walls (2 x t thick)
    ops.beamIntegration('Legendre', 2, 2, 3)
    nb = 8; btags = []; bnodes = []; y0s = []
    for ib, br in enumerate(braces):
        run_ = math.hypot(br['dx'], br['dy']) * (1 if br['dx'] >= 0 else -1)
        x0, y0 = run_, L - br['h'] * L / 3810.0; y0s.append(y0)
        Lb = math.hypot(x0, L - y0); imp = Lb / 1000.0
        ux, uy = (0 - x0) / Lb, (L - y0) / Lb; nx_, ny_ = -uy, ux
        base = 1000 + 100 * ib
        for i in range(nb + 1):
            s = i / nb; off = imp * math.sin(math.pi * s)
            ops.node(base + i, x0 + ux * Lb * s + nx_ * off, y0 + uy * Lb * s + ny_ * off)
        ops.fix(base, 1, 1, 0)
        ops.equalDOF(top, base + nb, 1, 2)                                   # pinned to C3's top
        ops.geomTransf('Corotational', 10 + ib)
        for i in range(nb):
            t = base + 50 + i; ops.element('dispBeamColumnThermal', t, base + i, base + i + 1, 10 + ib, 2); btags.append(t)
        bnodes.append((base, base + nb, Lb))
    # C3 starts at P0: at t = 0 everything at the top node is linear-elastic, so split Q by stiffness
    kbv = sum(2.0e5 * s0['A'] / Lb * ((L - y0_) / Lb) ** 2 for (_, _, Lb), y0_ in zip(bnodes, y0s))
    Q = P0 * 1e3 * (kc + kbv + K_rest * 1000.0) / kc
    ops.timeSeries('Linear', 3); ops.pattern('Plain', 3, 3); ops.load(top, 0.0, -Q, 0.0)
    fire._solver(); ops.integrator('LoadControl', 0.1); ops.analyze(10)
    ops.loadConst('-time', 0.0)
    Tref = 1000.0
    # C3 temperature drives the pseudo-time; braces follow their own history mapped onto it
    ts_c = [h[2] / Tref for h in hist]; tb_c = [hb_[2] / Tref for hb_ in hb]
    pts_t, pts_v = [], []
    for a, v in zip(ts_c, tb_c):
        if not pts_t or a > pts_t[-1] + 1e-9: pts_t.append(a); pts_v.append(v)
        else: pts_v[-1] = v
    ops.timeSeries('Linear', 2); ops.pattern('Plain', 2, 2)
    for i in range(NEL): ops.eleLoad('-ele', i + 1, '-type', '-beamThermal', Tref, -b / 2, Tref, b / 2)
    ops.timeSeries('Path', 4, '-time', *pts_t, '-values', *pts_v); ops.pattern('Plain', 4, 4)
    for t in btags: ops.eleLoad('-ele', t, '-type', '-beamThermal', Tref, -bb / 2, Tref, bb / 2)

    u0 = ops.nodeDisp(top, 2)
    def state(t, Tg, Ts, Tb):
        ops.reactions()
        Fc = ops.nodeReaction(1, 2) / 1e3
        Fb = sum(ops.nodeReaction(bn[0], 2) for bn in bnodes) / 1e3          # vertical component, + = braces push up on the floor
        u = ops.nodeDisp(top, 2) - u0
        return dict(t=round(t, 2), Tg=round(Tg, 1), T=round(Ts, 1), Tb=round(Tb, 1), F=round(Fc, 1), Fbr=round(Fb, 1),
                    Frest=round(-K_rest * u, 1), u=round(u, 3))
    rec = [state(0, 20, 20, 20)]; lam = 0.0; fail = None
    for (t, Tg, Ts), (_, _, Tb) in zip(hist[1:], hb[1:]):
        target = Ts / Tref; dl = target - lam
        if dl <= 0: rec.append(state(t, Tg, Ts, Tb)); continue
        ok = -1; nsub = 1
        while nsub <= 256:
            ops.integrator('LoadControl', dl / nsub); ok = 0
            for _ in range(nsub):
                ok = ops.analyze(1)
                if ok != 0: break
            if ok == 0: break
            nsub *= 4
        if ok != 0: fail = dict(t=t, why='non-convergence (C3 buckling)'); break
        lam = target; rec.append(state(t, Tg, Ts, Tb))
    return dict(key=key, P0=P0, K_all=round(K_all, 1), K_rest=round(K_rest, 1), braces=braces, brace_ApV=round(ApV_b, 1),
                layers=layers, unprotected_braces=unprotected_braces, hist=rec, fail=fail)


if __name__ == '__main__':
    D = json.load(open('out/designs.json'))
    for key in sys.argv[1:]:
        P0 = D[key]['P0']
        res = {}
        for tag, unp in (('protected', False), ('unprotected', True)):
            r = run(key, P0, unprotected_braces=unp); h = r['hist']
            Fm = max(h, key=lambda x: x['F'])
            r['summary'] = dict(Fmax=Fm['F'], t_peak=Fm['t'], Fmax_Cu=round(Fm['F'] / CU, 3), P0_Cu=round(P0 / CU, 3),
                                end=h[-1]['t'], fail=r['fail'], Fbr0=h[0]['Fbr'], Fbr_max=max(x['Fbr'] for x in h), Fbr_min=min(x['Fbr'] for x in h))
            res[tag] = r
            print(key, tag, 'K_all', r['K_all'], 'K_rest', r['K_rest'], r['summary'], flush=True)
        json.dump(res, open(f'out/firebrace_{key}.json', 'w'), indent=1)
