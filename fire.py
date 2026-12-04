"""Virtual 1-DOF hybrid fire tests of the C3 specimen in OpenSeesPy.

Physical substructure: 2D column (3 759 mm, fixed-fixed, top free to move axially),
corotational, 10 elements, L/1000 sinusoidal imperfection about the weak axis.
Numerical substructure: linear axial spring K_sub at the top (exact condensation of the
linear 3D building model in model.py at the C3 interface).
Initial state: the column carries P_fire; the applied top load Q = P_fire (1 + K/k_c) is held
constant, so restrained expansion and load shedding come out of the analysis.

Steel  : dispBeamColumnThermal + FiberThermal + Steel01Thermal (EC3 reductions, thermal strain),
         temperature from EN 1993-1-2 Eq. 4.27 (board protection, 15.9 mm Type X gypsum, ISO 834).
Timber : EN 1995-1-2 reduced cross-section (protected, tch = 2.8hp - 14), rebuilt every minute as an
         elastic-perfectly-plastic fibre column (fc,fi = 1.15 fc).
Failure: the run continues to non-convergence or 180 min; the first time of each criterion is recorded in 'crit':
EN 1363-1 contraction > L/100, rate > 3L/1000 per min, loss of stability (specimen axial tangent stiffness <= 0, or
non-convergence), and F >= buckling resistance N_b,fi (EN 1993-1-2 4.2.3.2 / EN 1995-1-2 reduced section; hist 'Nb').
'fail' (end of run) keeps the old meaning: the first of the EN 1363-1 criteria and non-convergence.
"""
import json, math, os, sys
import numpy as np
import openseespy.opensees as ops

L = 3759.0; NEL = 10
W310 = dict(d=308., b=305., tf=15.4, tw=9.9, A=12300.)
GL = dict(b=297., d=298.)


# EN 1993-1-2 Table 3.1 reduction factors (yield k_y, elastic modulus k_E)
_KT = [20, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000, 1100, 1200]
_KY = [1, 1, 1, 1, 1, .78, .47, .23, .11, .06, .04, .02, 0]
_KE = [1, 1, .9, .8, .7, .6, .31, .13, .09, .0675, .045, .0225, 0]


def _interp(x, xs, ys):
    if x <= xs[0]: return ys[0]
    for i in range(1, len(xs)):
        if x <= xs[i]: return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1])
    return ys[-1]


def steel_Nb(T, fy=350.0, E=2.0e5, lfi=0.5 * L):
    """EN 1993-1-2 4.2.3.2 buckling resistance (kN), weak axis, buckling length 0.5L (fixed-fixed as in the model), gamma_M,fi = 1."""
    d, b, tf, tw, A = W310['d'], W310['b'], W310['tf'], W310['tw'], W310['A']
    Iy = 2 * tf * b ** 3 / 12 + (d - 2 * tf) * tw ** 3 / 12; i = math.sqrt(Iy / A)
    ky, kE = _interp(T, _KT, _KY), _interp(T, _KT, _KE)
    if ky <= 0 or kE <= 0: return 0.0
    lam = lfi / i / (math.pi * math.sqrt(E / fy)); lt = lam * math.sqrt(ky / kE)
    a = 0.65 * math.sqrt(235 / fy); ph = 0.5 * (1 + a * lt + lt * lt); chi = 1 / (ph + math.sqrt(ph * ph - lt * lt))
    return chi * A * ky * fy / 1e3


def iso834(t):
    return 20 + 345 * math.log10(8 * t + 1)


# ---------- EN 1993-1-2 material ----------
def ca_steel(T):
    if T < 600: return 425 + 0.773 * T - 1.69e-3 * T ** 2 + 2.22e-6 * T ** 3
    if T < 735: return 666 + 13002 / (738 - T)
    if T < 900: return 545 + 17820 / (T - 731)
    return 650.0


def steel_temperature(tmax=180.0, dt=5.0, out_every=60, lam_p=0.2, rho_p=800., c_p=1700., d_p=15.9e-3, ApV=99.7, t_delay=12.0, t_falloff=None):
    """returns list of (t_min, Tg, Ts). Board box protection, moisture plateau t_delay min at 100 C."""
    out = []; Ts = 20.0; t = 0.0; Tg_old = 20.0; plateau = 0.0
    while t <= tmax * 60 + 1e-9:
        Tg = iso834(t / 60) if t > 0 else 20.0
        if abs(t % out_every) < 1e-6:
            out.append((t / 60, Tg, Ts))
        t += dt; Tgn = iso834(t / 60)
        ca = ca_steel(Ts)
        if t_falloff is not None and t / 60 > t_falloff:
            # unprotected, EN 1993-1-2 4.2.5.1, ksh = 1 for box
            Tm = Tgn; hc = 25 * (Tm - Ts) + 0.7 * 5.67e-8 * ((Tm + 273) ** 4 - (Ts + 273) ** 4)
            Ts += ApV / (ca * 7850) * hc * dt
        else:
            phi = c_p * rho_p / (ca * 7850) * d_p * ApV
            dT = lam_p * ApV / (d_p * ca * 7850) * (Tgn - Ts) / (1 + phi / 3) * dt - (math.exp(phi / 10) - 1) * (Tgn - Tg_old)
            dT = max(dT, 0.0)
            if Ts + dT >= 100 and plateau < t_delay * 60:
                plateau += dt; Ts = min(Ts + dT, 100.0)
            else:
                Ts += dT
        Tg_old = Tgn
    return out


# ---------- heating method switch: 'en' (EN simplified, default) or 'ht' (2D heat transfer, heat.py) ----------
HEAT = 'en'
_HT = {}


def ht_results():
    if not _HT:
        import heat
        if os.path.exists('out/heat.json'):
            _HT.update(json.load(open('out/heat.json')))
        else:
            _HT.update(steel=heat.run('steel'), glulam=heat.run('glulam'))
            json.dump(_HT, open('out/heat.json', 'w'), separators=(',', ':'))
    return _HT


def steel_T_hist(tmax=180.0, layers=1, **tk):
    """layers: number of 15.9 mm Type X layers (1, or 2 for the 12-storey steel cases). EN: d_p = 15.9 mm x layers and the
    moisture plateau scaled with thickness (12 min per layer)."""
    if HEAT == 'ht':
        R = ht_results()
        if layers == 2 and 'steel2' not in R:
            import heat; R['steel2'] = heat.run('steel2'); json.dump(R, open('out/heat.json', 'w'), separators=(',', ':'))
        return [(r['t'], r['Tg'], r['T']) for r in R['steel2' if layers == 2 else 'steel'] if r['t'] <= tmax + 1e-9]
    if layers != 1:
        tk = dict(tk, d_p=15.9e-3 * layers, t_delay=12.0 * layers)
    return steel_temperature(tmax, **tk)


def char_hist(tmin):
    if HEAT == 'ht':
        g = ht_results()['glulam']; ts = [r['t'] for r in g]; ds = [r['dc'] for r in g]
        dc = float(np.interp(tmin, ts, ds))
        t0 = next((r['t'] for r in g if r['dc'] > 0), None)          # start of charring from the 300 C isotherm
        k0 = 0.0 if t0 is None or tmin <= 0 else min(1.0, tmin / t0)
        return dc, dc + k0 * 7.0, t0 or 0.0
    return char_depth(tmin)


# ---------- EN 1995-1-2 charring ----------
def char_depth(tmin, hp=15.9, tf=40.0, bn=0.7):
    tch = 2.8 * hp - 14
    k2 = 1 - 0.018 * hp
    if tmin <= tch: dc = 0.0
    elif tmin <= tf: dc = k2 * bn * (tmin - tch)
    else:
        d1 = k2 * bn * (tf - tch)
        ta = min((25 - d1) / (2 * bn) + tf, 1e9) if d1 < 25 else tf
        if tmin <= ta: dc = d1 + 2 * bn * (tmin - tf)
        else: dc = d1 + 2 * bn * (ta - tf) + bn * (tmin - ta)
    k0 = min(1.0, tmin / tch) if tmin < tch else 1.0
    return dc, dc + k0 * 7.0, tch


def _solver(tol=1e-5, it=60):
    ops.system('FullGeneral'); ops.numberer('Plain'); ops.constraints('Plain')
    ops.test('NormDispIncr', tol, it); ops.algorithm('Newton'); ops.analysis('Static')


def spec_tangent(top, kspring):
    """Axial tangent stiffness of the specimen alone at its top (kN/mm): the system tangent condensed to the top vertical
    DOF, minus the substructure spring's tangent. <= 0 means the column has lost axial stability."""
    import numpy as np
    A = np.array(ops.printA('-ret')); n = int(round(len(A) ** 0.5)); A = A.reshape(n, n)
    i = ops.nodeDOFs(top)[1]; o = [j for j in range(n) if j != i]
    try:
        k = A[i, i] - A[i, o] @ np.linalg.solve(A[np.ix_(o, o)], A[o, i])
    except np.linalg.LinAlgError:
        return 0.0
    return (k - kspring) / 1e3


def _crit(rec, crit, dt, kt):
    """Record the first time each failure criterion is met (EN 1363-1 contraction h/100, rate 3h/1000 per min, tangent <= 0)."""
    s = rec[-1]; t = s['t']
    if crit['contraction'] is None and -s['u'] > L / 100: crit['contraction'] = t
    if crit['rate'] is None and len(rec) > 1 and (rec[-2]['u'] - s['u']) / dt > 3 * L / 1000: crit['rate'] = t
    if crit['stability'] is None and kt is not None and kt <= 0: crit['stability'] = t
    if crit.get('buckling') is None and s.get('Nb') is not None and s['F'] >= s['Nb']: crit['buckling'] = t


def _fail(crit):
    """End of run as before: the first of the EN 1363-1 criteria and non-convergence."""
    c = [(crit[k], k) for k in ('contraction', 'rate', 'nonconvergence') if crit[k] is not None]
    if not c: return None
    t, k = min(c)
    return dict(t=t, why='EN 1363-1 axial criterion' if k != 'nonconvergence' else 'non-convergence (buckling)')


def _geometry(nel=NEL, imp=L / 1000):
    for i in range(nel + 1):
        y = L * i / nel
        ops.node(i + 1, imp * math.sin(math.pi * y / L), y)
    top = nel + 1
    ops.fix(1, 1, 1, 1); ops.fix(top, 1, 0, 1)   # fixed-fixed, top slides axially
    ops.node(100, 0.0, L); ops.fix(100, 1, 1, 1)
    ops.geomTransf('Corotational', 1)
    return top


LAYERS12 = 2   # gypsum layers on C3 in the 12-storey steel buildings (S0/S1, W1, W2, S1E, E2); S2/S2E keep 1


def steel_hybrid(P0, K, tmax=180.0, dt=1.0, fy=350.0, spring=None, layers=1, **tk):
    """spring: None = linear K_sub; or a backbone dict(pos=[[u,F]x3], neg=[[u,F]x3]) in mm / kN (positive values,
    from braced_c3.pushover) for a nonlinear restraint that can cap the added load (brace buckling or yielding)."""
    hist = steel_T_hist(tmax, layers=layers, **tk)
    ops.wipe(); ops.model('basic', '-ndm', 2, '-ndf', 3)
    top = _geometry()
    ops.uniaxialMaterial('Steel01Thermal', 1, fy, 2.0e5, 0.001)
    ops.section('FiberThermal', 1)
    d, b, tf, tw = W310['d'], W310['b'], W310['tf'], W310['tw']
    # weak-axis bending: fibre coordinate along flange width
    ops.patch('rect', 1, 20, 1, -b / 2, 0.0, b / 2, tf)
    ops.patch('rect', 1, 20, 1, -b / 2, 0.0, b / 2, tf)
    ops.patch('rect', 1, 2, 1, -tw / 2, 0.0, tw / 2, d - 2 * tf)
    ops.beamIntegration('Legendre', 1, 1, 3)
    for i in range(NEL): ops.element('dispBeamColumnThermal', i + 1, i + 1, i + 2, 1, 1)
    kc = 2.0e5 * W310['A'] / L
    if spring is not None:
        p, n = spring['pos'], spring['neg']
        ops.uniaxialMaterial('Hysteretic', 50, *[v for pt in p for v in (pt[1] * 1e3, pt[0])],
                             *[v for pt in n for v in (-pt[1] * 1e3, -pt[0])], 1.0, 1.0, 0.0, 0.0, 0.0)
        ops.element('zeroLength', 200, 100, top, '-mat', 50, '-dir', 2)
    elif K > 0:
        ops.uniaxialMaterial('Elastic', 50, K * 1000.0)
        ops.element('zeroLength', 200, 100, top, '-mat', 50, '-dir', 2)
    Q = P0 * 1e3 * (1 + K * 1000.0 / kc)
    if spring is not None:
        # start exactly at P0 in the column: the top moves down by P0/kc, so the spring carries its NEGATIVE-branch force there
        # (the pushover backbone is not symmetric, e.g. W2's tension-only diagonals are slack when C3 moves down)
        u0_ = P0 * 1e3 / kc; pts = [(0.0, 0.0)] + [(pt[0], pt[1] * 1e3) for pt in spring['neg']]
        Fs0 = pts[-1][1]
        for (ua, fa), (ub, fb) in zip(pts, pts[1:]):
            if u0_ <= ub: Fs0 = fa + (fb - fa) * (u0_ - ua) / (ub - ua); break
        Q = P0 * 1e3 + Fs0
    ops.timeSeries('Linear', 1); ops.pattern('Plain', 1, 1); ops.load(top, 0.0, -Q, 0.0)
    _solver(); ops.integrator('LoadControl', 0.1); ok = ops.analyze(10)
    ops.loadConst('-time', 0.0)
    ops.timeSeries('Linear', 2); ops.pattern('Plain', 2, 2)
    Tref = 1000.0
    for i in range(NEL):
        ops.eleLoad('-ele', i + 1, '-type', '-beamThermal', Tref, -b / 2, Tref, b / 2)
    rec = []; u0 = ops.nodeDisp(top, 2); lam = 0.0
    def state(t, Tg, Ts):
        u = ops.nodeDisp(top, 2)
        if spring is None:
            Fs = Q / 1e3 + K * u  # column force from equilibrium: Q - spring
        else:
            ops.reactions(); Fs = ops.nodeReaction(1, 2) / 1e3   # base reaction = column force
        latmax = max(abs(ops.nodeDisp(i + 1, 1)) for i in range(NEL + 1))
        ks = K * 1000.0 if spring is None else ops.eleResponse(200, 'material', '1', 'tangent')[0]
        kt = spec_tangent(top, ks)
        return dict(t=round(t, 2), Tg=round(Tg, 1), T=round(Ts, 1), F=round(Fs, 1), u=round(u - u0, 3), w=round(latmax, 2), kt=round(kt, 2), kns=round(ks / 1e3, 2), Nb=round(steel_Nb(Ts), 1))
    rec.append(state(0, 20, 20))
    crit = dict(contraction=None, rate=None, stability=None, nonconvergence=None, buckling=None)
    for (t, Tg, Ts) in hist[1:]:
        target = Ts / Tref
        dl = target - lam
        if dl <= 0:
            rec.append(state(t, Tg, Ts)); continue
        ok = -1; nsub = 1
        while nsub <= 64:
            ops.integrator('LoadControl', dl / nsub)
            ok = 0
            for _ in range(nsub):
                ok = ops.analyze(1)
                if ok != 0: break
            if ok == 0: break
            nsub *= 4
        if ok != 0:
            crit['nonconvergence'] = t
            if crit['stability'] is None: crit['stability'] = t
            break
        lam = target
        s = state(t, Tg, Ts); rec.append(s); _crit(rec, crit, dt, s['kt'])
    return dict(hist=rec, fail=_fail(crit), crit=crit, Q=Q / 1e3, kc=kc / 1e3)


def timber_capacity(tmin, fc=25.2, E=10300.):
    dc, de, tch = char_hist(tmin)
    br, dr = GL['b'] - 2 * de, GL['d'] - 2 * de
    fcf = 1.15 * fc; E05f = 1.15 * 0.87 * E
    i = min(br, dr) / math.sqrt(12)
    lam = 0.5 * L / i                     # fixed-fixed effective length 0.5L
    lr = lam / math.pi * math.sqrt(fcf / E05f)
    k = 0.5 * (1 + 0.1 * (lr - 0.3) + lr ** 2); kc = min(1.0, 1 / (k + math.sqrt(k * k - lr * lr)))
    return dict(dc=dc, de=de, br=br, dr=dr, Pfi=kc * fcf * br * dr / 1e3)


def timber_hybrid(P0, K, tmax=180.0, dt=1.0, fc=25.2, E=10300.):
    """Rebuild the reduced-section fibre column each step (path-independent elastic-plastic)."""
    kc0 = E * GL['b'] * GL['d'] / L
    Q = P0 * 1e3 * (1 + K * 1000.0 / kc0)
    rec = []; u0 = None; t = 0.0
    crit = dict(contraction=None, rate=None, stability=None, nonconvergence=None, buckling=None)
    while t <= tmax + 1e-9:
        cap = timber_capacity(t, fc, E)
        br, dr = cap['br'], cap['dr']
        ops.wipe(); ops.model('basic', '-ndm', 2, '-ndf', 3)
        top = _geometry()
        fcf = 1.15 * fc
        ops.uniaxialMaterial('ElasticPP', 1, E, 10 * fcf / E, -fcf / E)
        ops.section('Fiber', 1)
        ops.patch('rect', 1, 24, 1, -br / 2, -dr / 2, br / 2, dr / 2)
        ops.beamIntegration('Legendre', 1, 1, 3)
        for i in range(NEL): ops.element('dispBeamColumn', i + 1, i + 1, i + 2, 1, 1)
        if K > 0:
            ops.uniaxialMaterial('Elastic', 50, K * 1000.0)
            ops.element('zeroLength', 200, 100, top, '-mat', 50, '-dir', 2)
        ops.timeSeries('Linear', 1); ops.pattern('Plain', 1, 1); ops.load(top, 0.0, -Q, 0.0)
        _solver(); ok = 0; n = 20
        ops.integrator('LoadControl', 1.0 / n)
        for _ in range(n):
            ok = ops.analyze(1)
            if ok != 0: break
        if ok != 0:
            crit['nonconvergence'] = t
            if crit['stability'] is None: crit['stability'] = t
            break
        u = ops.nodeDisp(top, 2)
        kt = spec_tangent(top, K * 1000.0)
        if u0 is None: u0 = u
        F = Q / 1e3 + K * u
        latmax = max(abs(ops.nodeDisp(i + 1, 1)) for i in range(NEL + 1))
        s = dict(t=round(t, 2), Tg=round(iso834(t) if t > 0 else 20, 1), dc=round(cap['dc'], 1), F=round(F, 1), u=round(u - u0, 3), w=round(latmax, 2), Pfi=round(cap['Pfi'], 1), Nb=round(cap['Pfi'], 1), kt=round(kt, 2), kns=round(K, 2))
        rec.append(s); _crit(rec, crit, dt, kt)
        t += dt
    fail = _fail(crit)
    if fail and fail['why'].startswith('non-conv'): fail['why'] = 'non-convergence (buckling of residual section)'
    return dict(hist=rec, fail=fail, crit=crit, Q=Q / 1e3, kc=kc0 / 1e3)


if __name__ == '__main__':
    ONLY = None   # --only=T2,T1: rerun these cases and merge into the existing output file
    for a in sys.argv[1:]:
        if a.startswith('--heat='): HEAT = a.split('=', 1)[1]
        if a.startswith('--only='): ONLY = a.split('=', 1)[1].split(',')
    assert HEAT in ('en', 'ht'), 'use --heat=en or --heat=ht'
    print('heating:', 'EN simplified' if HEAT == 'en' else '2D heat transfer (heat.py)', file=sys.stderr)
    amb = {k: json.load(open(f'out/ambient_{k}.json')) for k in ('S01', 'S2', 'T01', 'T2')}
    sw = json.load(open('out/ksweep.json'))
    def Kset(key):
        row = sw[key]['K'][sw[key]['N'].index(amb[key]['N'])]
        return [row[0], amb[key]['Kc3'], row[-1]]
    tests = [('S0', 'S01', 'steel', [0.0]), ('S1', 'S01', 'steel', Kset('S01')), ('S2', 'S2', 'steel', Kset('S2')),
             ('T0', 'T01', 'timber', [0.0]), ('T1', 'T01', 'timber', [0.216, amb['T01']['Kc3'], Kset('T01')[2]]), ('T2', 'T2', 'timber', Kset('T2'))]
    FN = 'out/fire.json' if HEAT == 'en' else 'out/fire_ht.json'
    out = json.load(open(FN)) if ONLY else {}
    if ONLY: tests = [x for x in tests if x[0] in ONLY]
    REF = 'Fire D+0.25L+0.25S'; ALT = ['Fire D+0.5L+0.25S', 'Fire D+L+0.25S']
    combos = amb['S01']['combos']
    for tid, key, mat, Ks in tests:
        P0 = amb[key]['c3'][REF]['P']
        jobs = [(K, REF) for K in Ks]
        if tid != 'T2':  # other load levels at the central K (or K = 0 for the standard tests)
            Kc = Ks[0] if len(Ks) == 1 else Ks[1]
            jobs += [(Kc, c) for c in ALT]
        runs = []
        for K, cname in jobs:
            P = amb[key]['c3'][cname]['P']
            r = steel_hybrid(P, K, layers=(LAYERS12 if key == 'S01' else 1)) if mat == 'steel' else timber_hybrid(P, K)
            r['layers'] = (LAYERS12 if key == 'S01' else 1) if mat == 'steel' else 1
            r['K'] = K; r['load'] = cname[5:]; r['ci'] = combos.index(cname); r['P0'] = P; runs.append(r)
            P0r = P
            h = r['hist']; Fm = max(x['F'] for x in h); im = [x['F'] for x in h].index(Fm)
            r['Fmax'] = Fm; r['t_peak'] = h[im]['t']
            r['t50'] = next((x['t'] for x in h if x['F'] < 0.5 * P0r), None)
            r['t_end'] = r['fail']['t'] if r['fail'] else None
            h = r['hist']; Fmax = max(x['F'] for x in h)
            print(tid, r['load'], 'P0', round(P0r), 'K', round(K, 2), 'fail', r['fail'], 'Fmax', Fmax, 't_peak', r['t_peak'], 't50', r['t50'], 'last', h[-1], file=sys.stderr)
        out[tid] = dict(key=key, mat=mat, P0=P0, runs=runs)
    if not ONLY: out['steel_T'] = steel_T_hist()
    out['steel_T2'] = steel_T_hist(layers=LAYERS12)
    out['heat'] = HEAT
    json.dump(out, open(FN, 'w'), separators=(',', ':'))
