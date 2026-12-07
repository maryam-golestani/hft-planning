"""Numerical-only candidates: braced steel building (S01 geometry) with braced bays beside C3.
  S1W  chevron, wind design (Winnipeg)
  S1E  chevron, seismic design (Vancouver, CSA S16 Type LD CBF; capacity-designed chevron beams)
  S1V  V braces into C3's top (storey-1 braces land on the foundation), wind design (Winnipeg)
Steps: size braces (and S1E chevron beams) -> linear K_sub and C3 loads -> nonlinear restraint curve at C3
(pushover of the building with C3 removed, gravity on, braces that buckle and yield) -> virtual hybrid fire
tests of the W310x97 specimen with that nonlinear restraint, under the ISO 834 standard fire.
    python braced_c3.py [--heat=en|ht|both]      -> out/braced_c3.json
"""
import json, math, os, sys
import openseespy.opensees as ops
import model
from model import build, solve, c3_stiffness, wind_forces, SEC, E_S, H, BRSEC, GIRDER_C3

FY, PHI, FYE = 350.0, 0.9, 460.0
KEYS = ('S1W', 'S1E', 'S1V', 'W1', 'W2', 'E1', 'E2', 'S2E', 'S2E_R')
REF = {'D': 1.0, 'L': 0.25, 'S': 0.25}          # reference fire load (D + 0.25L + 0.25S)


HSS = model.HSS


def s16_Cr(A, r, KL, Fy=FY, phi=PHI):
    lam = KL / r * math.sqrt(Fy / (math.pi ** 2 * E_S))
    return phi * A * Fy * (1 + lam ** 2.68) ** (-1 / 1.34)


# ---------- lateral loads ----------
def seismic_forces(R):
    """NBC equivalent static force, Vancouver site class C (approx. NBC 2015 values S(1.0)=0.425, S(2.0)=0.257),
    Ta = 0.025 hn, Mv = 1, IE = 1, Type LD CBF Rd = 2.0, Ro = 1.3."""
    ld = model.LOADS[R.key]; A = R.b['nx'] * R.b['sx'] * R.b['ny'] * R.b['sy'] / 1e6
    w = {k: A * (ld['D'] if k < R.N else ld['Droof'] + 0.25 * ld['S']) for k in range(1, R.N + 1)}   # kN
    hn = R.N * H / 1000; Ta = 0.025 * hn
    S = 0.425 + (0.257 - 0.425) * (Ta - 1.0) if Ta > 1 else 0.425
    W = sum(w.values()); V = S * W / (2.0 * 1.3)
    Ft = min(0.07 * Ta * V, 0.25 * V)
    sh = sum(w[k] * k for k in w)
    F = {k: (V - Ft) * w[k] * k / sh * 1e3 for k in w}; F[R.N] += Ft * 1e3
    return F, dict(W=W, V=V, Ta=Ta, S=S)


def run_lat(key, grav, lat, dirn):
    """linear analysis: gravity factors + lateral storey forces (N) in X (dirn 1) or Y (2); returns brace forces"""
    R = build(key, cases=grav)
    for k, Fk in lat.items():
        v = [0.0] * 6; v[dirn - 1] = Fk; ops.load(R.masters[k], *v)
    solve()
    return R, {e['tag']: ops.basicForce(e['tag'])[0] for e in R.elems if e['kind'] == 'brace'}


def groups(R):
    # tag -> (line, group) by geometry: rebuild the same loop order as model.build
    out = {}; it = iter([e for e in R.elems if e['kind'] == 'brace'])
    for (p0, p1) in model.brace_bays(R.key, R.b):
        for k in range(1, R.N + 1):
            for _ in range(2):
                e = next(it); out[e['tag']] = (model.brace_line(R.b, p0, p1), min(2, (k - 1) * 3 // R.N), e)
    return out


def design(key, verbose=True):
    """size every brace group for the governing lateral case; S1E also gets capacity-designed chevron beams"""
    site = model.BUILD[key]['site']
    BRSEC[key] = {(l, g): HSS[len(HSS) // 2] for l in ('px', 'py', 'c') for g in range(3)}
    info = {}
    for it in range(5):
        R0 = build(key, cases=REF)
        if site == 'Winnipeg':
            Fw = wind_forces(R0)
            cases = [({'D': 1.25, 'L': 0.5}, {k: 1.4 * v for k, v in Fw.items()}), ({'D': 0.9}, {k: 1.4 * v for k, v in Fw.items()})]
            kl_max = 300
        else:
            Fe, info = seismic_forces(R0)
            cases = [({'D': 1.0, 'L': 0.5, 'S': 0.25}, Fe)]
            kl_max = 200          # S16 cl. 27.6 (Type LD) slenderness limit
        dem = {}
        for grav, lat in cases:
            for dirn in (1, 2):
                R, Nb = run_lat(key, grav, lat, dirn)
                for t, (l, g, e) in groups(R).items():
                    c = max(0.0, -Nb[t]); tn = max(0.0, Nb[t])
                    d = dem.setdefault((l, g), [0.0, 0.0, 0.0]); d[0] = max(d[0], c); d[1] = max(d[1], tn); d[2] = max(d[2], e['L'])
        new = {}
        for lg, (C, T, Lb) in dem.items():
            new[lg] = next(n for n in HSS if s16_Cr(SEC[n]['A'], SEC[n]['r'], Lb) >= C and PHI * SEC[n]['A'] * FY >= T
                           and Lb / SEC[n]['r'] <= kl_max)
        if verbose: print(key, 'iteration', it, {f'{l}{g}': n for (l, g), n in sorted(new.items())}, flush=True)
        if new == BRSEC[key]:
            break
        BRSEC[key] = new
    dd = {f'{l}{g}': dict(sec=BRSEC[key][(l, g)], Cf=round(dem[(l, g)][0] / 1e3), Tf=round(dem[(l, g)][1] / 1e3),
                          Cr=round(s16_Cr(SEC[BRSEC[key][(l, g)]]['A'], SEC[BRSEC[key][(l, g)]]['r'], dem[(l, g)][2]) / 1e3))
          for (l, g) in sorted(dem)}
    if site == 'Vancouver':
        # chevron beams beside C3: unbalanced load (Tu - 0.3 Cu) sin(theta) at midspan + gravity point load
        n = BRSEC[key][('c', 0)]; s = SEC[n]; Lb = math.hypot(3000, H); sn = H / Lb
        Tu = s['A'] * FYE; Cu = s16_Cr(s['A'], s['r'], Lb, FYE, 1.0)
        Pu = (Tu - 0.3 * Cu) * sn
        Pg = 6 * 3 * (4.55 + 0.5 * 2.4) * 1e3           # infill reaction at midspan, 1.0D + 0.5L (N)
        Mf = (Pu + Pg) * 6000 / 4
        g = next(x for x in ('W410x46', 'W460x74', 'W530x101', 'W610x125', 'W690x170', 'W760x196', 'W840x226', 'W920x289') if PHI * SEC[x]['Zx'] * FY >= Mf)
        GIRDER_C3[key] = g
        dd['chevron_beam'] = dict(sec=g, Pu=round(Pu / 1e3), Mf=round(Mf / 1e6))
        info = {k: round(v, 3) for k, v in info.items()}
    return dict(braces=dd, seismic=info)


# ---------- C3 loads and utilization ----------
def c3_force(key, f):
    R = build(key, cases=f); solve()
    e = next(e for e in R.elems if e['kind'] == 'spec')
    return ops.eleResponse(e['tag'], 'localForce')[0] / 1e3   # compression positive, kN


def pushover(key, P0, umax=60.0, du=0.5):
    """building with C3 removed, gravity (reference fire load) on and C3 replaced by its force P0;
    then C3's top is pushed up (+) or pulled down (-). Returns [[u mm, extra force kN], ...] for both senses."""
    curve = {}
    for sgn in (1, -1):
        eps0 = None
        if model.BUILD[key].get('c3b') in model.TONLY:
            # tension-only braces installed snug after the gravity load: their strain in a gravity run with the braces
            # slack becomes the initial strain, so they are stress-free when the push starts
            R0 = build(key, removed=True, cases=dict(REF, Pc3=P0 * 1e3), ton='slack'); solve()
            eps0 = {e['tag']: -ops.basicDeformation(e['tag'])[0] / e['L'] for e in R0.elems if e['kind'] == 'brace' and e['ten']}
        R = build(key, removed=True, nlbr=True, cases=dict(REF, Pc3=P0 * 1e3), ton='full', eps0=eps0)
        # displacement control through a stiff actuator spring on a free control node (DisplacementControl on a
        # rigid-diaphragm node does not converge with the Transformation handler)
        cn = 999999; ops.node(cn, *R.nodes[R.c3]); ops.fix(cn, 1, 1, 0, 1, 1, 1)
        ops.uniaxialMaterial('Elastic', cn, 1e8); ops.element('zeroLength', cn, R.c3, cn, '-mat', cn, '-dir', 3)
        ops.system('UmfPack'); ops.numberer('RCM'); ops.constraints('Transformation')
        ops.test('NormDispIncr', 1e-6, 50); ops.algorithm('Newton')
        ops.integrator('LoadControl', 0.1); ops.analysis('Static')
        if ops.analyze(10) != 0:
            raise RuntimeError('gravity step failed')
        ops.loadConst('-time', 0.0)
        u0 = ops.nodeDisp(R.c3, 3)
        ops.timeSeries('Linear', 2); ops.pattern('Plain', 2, 2); ops.load(cn, 0, 0, 1000.0, 0, 0, 0)  # 1 kN ref
        pts = [[0.0, 0.0]]; u = 0.0; step = du
        while abs(u) < umax:
            ops.integrator('DisplacementControl', cn, 3, sgn * step)
            ok = ops.analyze(1)
            if ok != 0:
                ops.algorithm('ModifiedNewton', '-initial'); ok = ops.analyze(1); ops.algorithm('Newton')
            if ok != 0:
                if step > du / 16: step /= 2; continue
                break
            u = ops.nodeDisp(R.c3, 3) - u0
            pts.append([round(u, 3), round(ops.getLoadFactor(2), 1)])
            step = du
        curve[sgn] = pts
        # brace states at the end of the push
    return curve[-1][::-1][:-1] + curve[1]


def backbone(curve):
    """3-point backbone each side (for a Hysteretic spring) from the pushover curve"""
    pos = [p for p in curve if p[0] > 0]; neg = [[-p[0], -p[1]] for p in curve if p[0] < 0][::-1]
    def three(side):
        K0 = side[0][1] / side[0][0]
        i1 = next((i for i, p in enumerate(side) if p[1] / p[0] < 0.85 * K0), len(side) // 3)
        Fs = [p[1] for p in side]; i2 = max(range(len(side)), key=lambda i: Fs[i])
        if i2 <= i1: i2 = (i1 + len(side) - 1) // 2
        i3 = len(side) - 1
        if i2 >= i3: i2 = i3 - 1
        if i1 >= i2: i1 = max(0, i2 - 1)
        return [side[i1], side[i2], side[i3]], K0
    p, Kp = three(pos); n, Kn = three(neg)
    return dict(pos=p, neg=n, K0=round((Kp + Kn) / 2, 2))


def save_design():
    d = {k: dict(brsec={f'{l}{g}': v for (l, g), v in BRSEC[k].items()}, girder=GIRDER_C3.get(k)) for k in KEYS if k in BRSEC}
    os.makedirs('out', exist_ok=True)
    json.dump(d, open(model.DESIGN_FILE, 'w'), indent=1)


def main():
    if '--design' in sys.argv:          # size the braces only (model.py then reads out/braced_design.json)
        for key in KEYS:
            design(key)
        save_design(); return
    heats = ['en']
    for a in sys.argv[1:]:
        if a.startswith('--heat='):
            v = a.split('=', 1)[1]; heats = ['en', 'ht'] if v == 'both' else [v]
    import fire
    kc = E_S * 12300 / fire.L   # specimen axial stiffness N/mm
    out = {}
    lat = json.load(open('out/lateral.json'))     # sizes from lateral.py (NBC 2020 wind / seismic design)
    designs = {key: dict(braces=lat[key]['braces'], seismic=lat[key].get('seismic'), lateral=lat[key]) for key in KEYS}
    keys = [a for a in sys.argv[1:] if not a.startswith('--')] or list(KEYS)
    prev = json.load(open('out/braced_c3.json')) if os.path.exists('out/braced_c3.json') else {}
    out.update({k: v for k, v in prev.items() if k in KEYS and k not in keys})
    for key in keys:
        d = designs[key]
        K = c3_stiffness(key)[0]
        Cr = s16_Cr(12300, 76.9, fire.L) / 1e3
        fa = f'out/ambient_{key}.json'
        if os.path.exists(fa):     # same C3 loads as the member checks (live-load reduction applied), like S0/S1
            c3 = json.load(open(fa))['c3']
            P0 = c3['Fire D+0.25L+0.25S']['P']
            Pc = {'D+0.5L+0.25S': c3['Fire D+0.5L+0.25S']['P'], 'D+L+0.25S': c3['Fire D+L+0.25S']['P'],
                  '1.25D+1.5L+1.0S': c3['C2 1.25D+1.5L+1.0S']['P']}
            eta_amb = max(v['u'] for n, v in c3.items() if n[0] == 'C')
        else:
            P0 = c3_force(key, REF)
            Pc = {n: c3_force(key, f) for n, f in (('D+0.5L+0.25S', {'D': 1, 'L': 0.5, 'S': 0.25}), ('D+L+0.25S', {'D': 1, 'L': 1, 'S': 0.25}),
                                                    ('1.25D+1.5L+1.0S', {'D': 1.25, 'L': 1.5, 'S': 1.0}))}
            eta_amb = Pc['1.25D+1.5L+1.0S'] / Cr
        curve = pushover(key, P0)
        bb = backbone(curve)
        print(key, 'K', round(K, 1), 'beta', round(K * 1e3 / kc, 3), 'P0', round(P0), 'backbone', bb, flush=True)
        runs = []
        for hm in heats:
            fire.HEAT = hm; fire._HT.clear()
            for kind in ('linear', 'nonlinear'):
                r = fire.steel_hybrid(P0, K, spring=(bb if kind == 'nonlinear' else None), layers=(1 if key in ('S2E', 'S2E_R') else fire.LAYERS12))
                h = r['hist']; Fm = max(x['F'] for x in h)
                r.update(K=K, load='D+0.25L+0.25S', P0=P0, spring=kind, heat=hm, Fmax=Fm, t_peak=h[[x['F'] for x in h].index(Fm)]['t'],
                         t50=next((x['t'] for x in h if x['F'] < 0.5 * P0), None), Fmin=min(x['F'] for x in h),
                         t_end=r['fail']['t'] if r['fail'] else None)
                runs.append(r)
                print(' ', hm, kind, 'fail', r['fail'], 'Fmax', round(Fm), 't_peak', r['t_peak'], 't50', r['t50'], 'Fmin', round(r['Fmin']), flush=True)
        for hm in heats:   # matched standard furnace test: same specimen, same P0, K = 0 (constant load)
            fire.HEAT = hm; fire._HT.clear()
            r = fire.steel_hybrid(P0, 0.0); h = r['hist']; Fm = max(x['F'] for x in h)
            r.update(K=0.0, load='D+0.25L+0.25S', P0=P0, spring='standard', heat=hm, Fmax=Fm, t_peak=h[[x['F'] for x in h].index(Fm)]['t'],
                     t50=next((x['t'] for x in h if x['F'] < 0.5 * P0), None), Fmin=min(x['F'] for x in h),
                     t_end=r['fail']['t'] if r['fail'] else None)
            runs.append(r)
            print(' ', hm, 'standard (K = 0)', 'fail', r['fail'], 'crit', r['crit'], flush=True)
        out[key] = dict(key=key, layout=model.BUILD[key].get('c3b'), site=model.BUILD[key]['site'], design=d, K=K, beta=K * 1e3 / kc,
                        P0=P0, Pc3=Pc, eta_ambient=eta_amb, eta_fire=P0 / Cr, curve=curve, backbone=bb, runs=runs)
        os.makedirs('out', exist_ok=True)
        json.dump(out, open('out/braced_c3.json', 'w'), separators=(',', ':'))


if __name__ == '__main__':
    main()
