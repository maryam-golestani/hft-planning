"""Travelling-fire virtual hybrid tests (new S2 and T2), including cooling.

Fire: Travelling Fires Methodology (Stern-Gottfried & Rein 2012) on the ground storey,
fire band 25 % of the 24 m plan travelling in +X; q_f = 570 MJ/m2, RHR = 500 kW/m2 -> burning
time 19 min, near field 1 200 C, far field by Alpert's ceiling-jet correlation (H = 3.81 m).
After burn-out at the far end, gas cools at 10 C/min.  The furnace follows the gas history at C3.

Substructure heating: every ground-storey steel column is heated by its own local gas history
(same protection as the specimen); its free elongation moves the C3 interface through
influence coefficients g_j from the linear 3D OpenSees model (C3 removed).  In the 1-DOF test
this is a prescribed displacement of the spring's far end.  Floor beams are kept at ambient.
Glulam neighbours: thermal elongation neglected (wood), so only the specimen is heated.
"""
import json, math, sys
import openseespy.opensees as ops
from model import build, solve, SEC, BUILD
import fire as F

W = 24.0; H = 3.81; QF = 570.0; RHR = 500.0; FRAC = 0.25
TB = QF / RHR * 1000 / 60.0          # burning time per area, min (19 min)
LF = FRAC * W                        # fire band length, m
SPREAD = LF / TB                     # m/min
T_END = TB * (1 + 1 / FRAC)          # whole floor burnt out (95 min)


def gas(x, t):
    """gas temperature at plan position x (m) and time t (min)."""
    if t <= 0: return 20.0
    lead = min(W, SPREAD * t); trail = max(0.0, SPREAD * (t - TB))
    if t > T_END:
        # decay from the far-field / near-field value at burn-out
        return max(20.0, gas(x, T_END) - 10.0 * (t - T_END))
    if trail <= x <= lead:
        # near field ramps over the first 3 min of local exposure
        tin = (x / SPREAD) if x > 0 else 0.0
        return min(1200.0, 20 + 1180 * min(1.0, (t - tin) / 3.0 + 0.001))
    # far field
    Q = RHR * (lead - trail) * W             # kW
    r = max(0.5, min(abs(x - lead), abs(x - trail)) if not (trail <= x <= lead) else 0.5)
    return min(1200.0, 20 + 5.38 * (Q / r) ** (2 / 3) / H) if Q > 0 else 20.0


def gas_hist(x, tmax=180):
    return [gas(x, t) for t in range(tmax + 1)]


def steel_T_from_gas(Tg, dt=5.0, lam_p=0.2, rho_p=800., c_p=1700., d_p=15.9e-3, ApV=99.7, t_delay=12.0):
    """EN 1993-1-2 4.27 with an arbitrary gas history (1-min samples); returns 1-min steel temps."""
    out = [20.0]; Ts = 20.0; pl = 0.0
    for m in range(1, len(Tg)):
        for s in range(int(60 / dt)):
            f0 = Tg[m - 1] + (Tg[m] - Tg[m - 1]) * s * dt / 60; f1 = Tg[m - 1] + (Tg[m] - Tg[m - 1]) * (s + 1) * dt / 60
            ca = F.ca_steel(Ts); phi = c_p * rho_p / (ca * 7850) * d_p * ApV
            dT = lam_p * ApV / (d_p * ca * 7850) * (f1 - Ts) / (1 + phi / 3) * dt - (math.exp(phi / 10) - 1) * (f1 - f0)
            if dT > 0 and Ts + dT >= 100 and pl < t_delay * 60:
                pl += dt; Ts = min(Ts + dT, 100.0)
            elif dT < 0:
                Ts = max(20.0, Ts + dT * (1 if f1 < Ts else 0))
            else:
                Ts += dT
        out.append(Ts)
    return out


def eps_th(T):
    return 1.2e-5 * T + 0.4e-8 * T * T - 2.416e-4 if T < 750 else (0.011 if T < 860 else 2e-5 * T - 0.0062)


def influence(key):
    """C3-top vertical displacement (mm) per 1 mm free elongation of each other ground column."""
    R = build(key, removed=True, cases=None)
    g = {}
    for e in [e for e in R.elems if e['kind'] == 'col' and e['grid'][2] == 1]:
        s = SEC[e['sec']]; k = s['E'] * s['A'] / e['L']
        R = build(key, removed=True, cases=None)
        ops.timeSeries('Linear', 1); ops.pattern('Plain', 1, 1)
        ops.load(e['n2'], 0, 0, k * 1.0, 0, 0, 0); ops.load(e['n1'], 0, 0, -k * 1.0, 0, 0, 0)
        solve(); g[e['grid'][:2]] = (ops.nodeDisp(R.c3, 3), R.nodes[e['n1']][0] / 1000)
    return g


def steel_travel(P0, K, gC3, uanch, tmax=180, fy=350.0):
    """1-DOF hybrid in pseudo-time (min): temperature and spring-anchor displacement histories."""
    TsC = steel_T_from_gas(gC3)
    ops.wipe(); ops.model('basic', '-ndm', 2, '-ndf', 3)
    L = F.L; top = F._geometry()
    ops.uniaxialMaterial('Steel01Thermal', 1, fy, 2.0e5, 0.001)
    ops.section('FiberThermal', 1)
    d, b, tf, tw = F.W310['d'], F.W310['b'], F.W310['tf'], F.W310['tw']
    ops.patch('rect', 1, 20, 1, -b / 2, 0.0, b / 2, tf); ops.patch('rect', 1, 20, 1, -b / 2, 0.0, b / 2, tf)
    ops.patch('rect', 1, 2, 1, -tw / 2, 0.0, tw / 2, d - 2 * tf)
    ops.beamIntegration('Legendre', 1, 1, 3)
    for i in range(F.NEL): ops.element('dispBeamColumnThermal', i + 1, i + 1, i + 2, 1, 1)
    kc = 2.0e5 * F.W310['A'] / L
    ops.remove('sp', 100, 2)
    ops.uniaxialMaterial('Elastic', 50, K * 1000.0); ops.element('zeroLength', 200, 100, top, '-mat', 50, '-dir', 2)
    Q = P0 * 1e3 * (1 + K * 1000.0 / kc)
    ops.timeSeries('Constant', 9); ops.pattern('Plain', 9, 9); ops.sp(100, 2, 0.0)
    ops.timeSeries('Linear', 1); ops.pattern('Plain', 1, 1); ops.load(top, 0.0, -Q, 0.0)
    ops.system('BandGeneral'); ops.numberer('Plain'); ops.constraints('Penalty', 1e14, 1e14)
    ops.test('NormDispIncr', 1e-5, 60); ops.algorithm('Newton'); ops.analysis('Static')
    ops.integrator('LoadControl', 0.1); ops.analyze(10); ops.loadConst('-time', 0.0)
    ops.timeSeries('Path', 2, '-dt', 1.0, '-values', *TsC[:tmax + 1])
    ops.pattern('Plain', 2, 2)
    for i in range(F.NEL): ops.eleLoad('-ele', i + 1, '-type', '-beamThermal', 1.0, -b / 2, 1.0, b / 2)
    ops.timeSeries('Path', 3, '-dt', 1.0, '-values', *uanch[:tmax + 1])
    ops.pattern('Plain', 3, 3); ops.sp(100, 2, 1.0)
    u0 = ops.nodeDisp(top, 2); rec = []; fail = None
    def st(t):
        u = ops.nodeDisp(top, 2); ua = ops.nodeDisp(100, 2)
        return dict(t=t, Tg=round(gC3[t], 1), T=round(TsC[t], 1), F=round(Q / 1e3 + K * (u - ua), 1), u=round(u - u0, 3), ua=round(ua, 3))
    rec.append(st(0))
    for t in range(1, tmax + 1):
        ok = -1; n = 1
        while n <= 64:
            ops.integrator('LoadControl', 1.0 / n); ok = 0
            for _ in range(n):
                ok = ops.analyze(1)
                if ok: break
            if ok == 0: break
            n *= 4
        if ok:
            fail = dict(t=t, why='non-convergence (buckling)'); break
        rec.append(st(t))
    return dict(hist=rec, fail=fail, K=K)


def timber_travel(P0, K, gC3, tmax=180):
    """Equivalent ISO time by incident-flux ratio drives the EN 1995-1-2 reduced section."""
    sig = 5.67e-11
    q = lambda T: max(0.0, sig * ((T + 273) ** 4 - 573.0 ** 4))
    teq = 0.0; rec = []; fail = None; u0 = None
    kc0 = 10300 * F.GL['b'] * F.GL['d'] / F.L; Q = P0 * 1e3 * (1 + K * 1000.0 / kc0)
    for t in range(0, tmax + 1):
        if t > 0 and gC3[t] > 300:
            teq += q(gC3[t]) / max(q(F.iso834(max(teq, 1.0))), 1e-9)
        cap = F.timber_capacity(teq)
        br, dr = cap['br'], cap['dr']
        ops.wipe(); ops.model('basic', '-ndm', 2, '-ndf', 3); top = F._geometry()
        ops.uniaxialMaterial('ElasticPP', 1, 10300., 10 * 29.0 / 10300, -29.0 / 10300)
        ops.section('Fiber', 1); ops.patch('rect', 1, 24, 1, -br / 2, -dr / 2, br / 2, dr / 2)
        ops.beamIntegration('Legendre', 1, 1, 3)
        for i in range(F.NEL): ops.element('dispBeamColumn', i + 1, i + 1, i + 2, 1, 1)
        ops.uniaxialMaterial('Elastic', 50, K * 1000.0); ops.element('zeroLength', 200, 100, top, '-mat', 50, '-dir', 2)
        ops.timeSeries('Linear', 1); ops.pattern('Plain', 1, 1); ops.load(top, 0.0, -Q, 0.0)
        F._solver(); ops.integrator('LoadControl', 0.05); ok = 0
        for _ in range(20):
            ok = ops.analyze(1)
            if ok: break
        if ok: fail = dict(t=t, why='non-convergence'); break
        u = ops.nodeDisp(top, 2); u0 = u if u0 is None else u0
        rec.append(dict(t=t, Tg=round(gC3[t], 1), teq=round(teq, 1), dc=round(cap['dc'], 1), F=round(Q / 1e3 + K * u, 1), u=round(u - u0, 3), Pfi=round(cap['Pfi'], 1)))
    return dict(hist=rec, fail=fail, K=K)


if __name__ == '__main__':
    amb = {k: json.load(open(f'out/ambient_{k}.json')) for k in ('S01', 'T01')}
    out = dict(meta=dict(TB=TB, LF=LF, SPREAD=SPREAD, T_END=T_END), gas={x: gas_hist(x) for x in (0, 6, 12, 18, 24)})
    # steel: neighbour columns heated
    g = influence('S01')
    lines = {}
    for (i, j), (gij, x) in g.items():
        lines[x] = lines.get(x, 0.0) + gij
    print('influence per x-line (mm at C3 per mm elongation of all columns on the line):', {x: round(v, 4) for x, v in lines.items()}, file=sys.stderr)
    Tcol = {x: steel_T_from_gas(gas_hist(x)) for x in lines}
    uanch = [sum(lines[x] * eps_th(Tcol[x][t]) * 3810.0 if Tcol[x][t] > 20 else 0.0 for x in lines) for t in range(181)]
    P0s = amb['S01']['c3']['Fire D+0.5L+0.25S']['P']; Ks = amb['S01']['Kc3']
    runs = []
    for K, anch in ((Ks, uanch), (Ks, [0.0] * 181)):
        r = steel_travel(P0s, K, gas_hist(12), anch); r['neighbours'] = anch is uanch; runs.append(r)
        h = r['hist']; print('S2tf', 'K', round(K, 2), 'neigh', r['neighbours'], 'fail', r['fail'], 'Fmax', max(x['F'] for x in h), 'Fmin', min(x['F'] for x in h), 'Tmax', max(x['T'] for x in h), file=sys.stderr)
    out['S2'] = dict(key='S01', mat='steel', P0=P0s, runs=runs, uanch=[round(v, 3) for v in uanch], Tcol={x: [round(v, 1) for v in Tcol[x]] for x in Tcol})
    P0t = amb['T01']['c3']['Fire D+0.5L+0.25S']['P']; Kt = amb['T01']['Kc3']
    rt = timber_travel(P0t, Kt, gas_hist(12))
    h = rt['hist']; print('T2tf fail', rt['fail'], 'Fmin', min(x['F'] for x in h), 'dc end', h[-1]['dc'], 'teq', h[-1]['teq'], file=sys.stderr)
    out['T2'] = dict(key='T01', mat='timber', P0=P0t, runs=[rt])
    json.dump(out, open('out/travel.json', 'w'), separators=(',', ':'))
