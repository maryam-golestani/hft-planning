"""Lateral design of the braced steel buildings (NBC 2020 Part 4, CSA S16).

Sites
  Winnipeg  wind governs (seismic hazard very low: Sa(0.2) = 0.080, below the NBC 4.1.8.1 threshold for SFRS design)
  Vancouver seismic + wind; site class C values from the 6th-generation model (Adams et al. 2019, 12CCEE, Table 2:
            values proposed for NBC 2020).  Replace SITES['Vancouver']['Sa'] with the NRCan NBC 2020 tool output for the
            exact site (XC) when available; everything below recomputes from it.

Wind (NBC 2020 4.1.7)
  q1/50 = 0.45 kPa (Winnipeg, Vancouver), Iw = 1.0 (ULS), 0.75 (SLS), open terrain.
  The buildings' first periods are > 1 s (fn < 1 Hz), so they are dynamically sensitive: dynamic procedure
  (Commentary I): Ce = (z/10)^0.28 >= 1.0, gust factor Cg from the B, s, F terms with damping 1.5 %.
  Cp = +0.8 windward, -0.5 leeward (leeward at Ce(H/2)).  Wind width = plan dimension normal to the wind.
  Load cases: A full in +/-X and +/-Y; B 75 % with eccentricity +/-0.15 b (partial loading / torsion);
  C 75 % in X and Y together.  (Cases B/C after NBC Commentary I, Fig. I-15, checked as an envelope.)
  Notional lateral loads 0.005 x factored gravity per storey (S16 8.4.1) added to the wind case;
  P-delta by U2 (S16 8.4.3), applied to the lateral load.  Drift limit under SLS wind h/500.

Seismic (NBC 2020 4.1.8, equivalent static force procedure)
  S(0.2) = max(Sa(0.2), Sa(0.5)); T = min(T_model, 2 x 0.025 hn) for forces; Mv = 1.0, J = 1.0, IE = 1.0.
  V = S(T) Mv IE W / (Rd Ro), >= S(2.0) Mv IE W/(Rd Ro), <= max(2/3 S(0.2), S(0.5)) IE W /(Rd Ro).
  Ft = 0.07 T V <= 0.25 V (0 when T <= 0.7 s).  Accidental torsion +/-0.10 Dn at every level.
  In each direction the lowest Rd Ro of the systems in that direction is used (NBC 4.1.8.9): the perimeter
  chevrons are Type LD (Rd 2.0, Ro 1.3), so E2's X direction also uses Rd Ro = 2.6.
  Drift: elastic x Rd Ro / IE <= 0.025 hs.  P-delta by U2 = 1 + sum(Cf Rd Df)/(sum(Vf) h) (S16 27.1.8.2).
  Load combination 1.0D + 0.5L + 0.25S + 1.0E (E = +/-Ex +/- torsion, +/-Ey +/- torsion).

Capacity design
  E1, S1E  Type LD CBF: brace probable resistances Tu = A Ry Fy, Cu = min(A Ry Fy, 1.2 Cr/phi), C'u = 0.2 A Ry Fy
           (Ry Fy = 460 MPa for HSS).  Columns: lesser of the brace-capacity forces and the forces from an analysis
           with Rd Ro = 1.3 (i.e. E x 2.6/1.3).  Brace b/t <= 375/sqrt(Fy) (Type LD), KL/r <= 200.
  E2       ductile EBF: shear links e = 1.0 m at C3 (e <= 1.6 Mp/Vp), Vp = 0.55 w d Fy, phi Vp >= Vf; link
           rotation (L/e) Rd Ro De/h <= 0.08 rad.  Braces, beam outside the link: forces at the link probable
           shear 1.3 Ry Vp (Ry = 1.1).  Columns: 1.15 Ry Vp, or the Rd Ro = 1.3 analysis, the lesser.
  C3 storey 1 stays the W310x97 specimen in every case; its capacity-design utilization is reported, not fixed.
Writes out/lateral_loads.json (storey forces used by model.apply_loads), out/braced_design.json (sizes) and
out/lateral.json (design summary for the tool).
    python lateral.py [KEY ...]
"""
import json, math, os, sys
import openseespy.opensees as ops
import model
from model import build, SEC, E_S, H, BRSEC, GIRDER_C3, LINKSEC, COLSEC, HSS, LAT, MFSEC, MFSEC_Y

FY, PHI, RYFY, RY = 350.0, 0.9, 460.0, 1.1
G = 9810.0

SITES = {
    'Winnipeg': dict(q50=0.45, Sa={0.2: 0.080, 0.5: 0.044, 1.0: 0.020, 2.0: 0.0080, 5.0: 0.0016, 10.0: 0.0005}, PGA=0.036,
                     src='Adams et al. (2019) 12CCEE Table 2, site class C; q50 NBC 2020 Table C-2'),
    'Vancouver': dict(q50=0.45, Sa={0.2: 1.1, 0.5: 0.82, 1.0: 0.47, 2.0: 0.28, 5.0: 0.075, 10.0: 0.032}, PGA=0.49,
                      src='Adams et al. (2019) 12CCEE Table 2, site class C (6th-generation values prepared for NBC 2020); '
                          'confirm with the NRCan NBC 2020 hazard tool for the site (XC)'),
}
SFRS = {   # per key: system name, Rd, Ro for the braces on gridline C (perimeter chevrons always Type LD 2.0/1.3)
    'S1E': ('Type LD CBF (chevron)', 2.0, 1.3), 'E1': ('Type LD CBF (diagonals)', 2.0, 1.3),
    'E2': ('Ductile EBF (shear links beside C3)', 4.0, 1.5),
}
KEYS_ALL = ('S01', 'S1W', 'S1E', 'S1V', 'W1', 'W2', 'E1', 'E2')
DESIGNED = ('S1W', 'S1E', 'S1V', 'W1', 'W2', 'E1', 'E2')    # S01 (S0/S1) braces kept as built, only checked
BEAMS = ['W410x46', 'W410x60', 'W460x74', 'W410x85', 'W530x101', 'W460x106', 'W610x125', 'W530x138', 'W690x170']
COLS = ['W310x97', 'W310x118', 'W310x143', 'W310x179', 'W310x226', 'W310x253', 'W310x283']
LINKS = sorted(['W410x46', 'W410x60', 'W460x74', 'W410x85', 'W530x101', 'W460x106', 'W610x125', 'W530x138', 'W310x97',
                'W310x118', 'W310x143', 'W310x179', 'W310x226'], key=lambda n: SEC[n]['A'])


def beam_outside_link(sec):
    """beam segment between the link and the far column at the link probable shear 1.3 Ry Vp: brace horizontal
    component as axial (all of it, conservative), link end moment Vu e / 2; resistances with Ry Fy (same steel as the link)"""
    sl = SEC[sec]; Vp = 0.55 * sl['w'] * sl['d'] * FY; Vu = 1.3 * RY * Vp; e = model.EBF_E
    th = math.atan2(H, 6000 - e); Pb = Vu / math.sin(th); Cb = Pb * math.cos(th); Mb = Vu * e / 2
    Crb = s16_Cr(sl['A'], sl['rx'], 6000 - e, RY * FY); Mrb = PHI * sl['Zx'] * RY * FY
    return dict(sec=sec, Vu=Vu, Pb=Pb, Cf=Cb, Mf=Mb, u=Cb / Crb + 0.85 * Mb / Mrb)


def s16_Cr(A, r, KL, Fy=FY, phi=PHI):
    lam = KL / r * math.sqrt(Fy / (math.pi ** 2 * E_S))
    return phi * A * Fy * (1 + lam ** 2.68) ** (-1 / 1.34)


def bt_ok(n, lim):
    b, t = n[3:].split('x')[0], n.split('x')[-1]
    b, t = float(b), float(t)
    return (b - 4 * t) / t <= lim / math.sqrt(FY)


# ---------------- loads ----------------
def floor_weights(key):
    b = model.BUILD[key]; ld = model.LOADS[key]; A = b['nx'] * b['sx'] * b['ny'] * b['sy'] / 1e6
    N = b['N']
    W = {k: A * (ld['D'] if k < N else ld['Droof'] + 0.25 * ld['S']) for k in range(1, N + 1)}       # kN, seismic weight
    Pf = {k: A * (1.25 * (ld['D'] if k < N else ld['Droof']) + (0.5 * ld['L'] if k < N else 0.5 * ld['S'])) for k in range(1, N + 1)}
    return W, Pf


def modal(key, sfrs_only=False):
    """first periods in X and Y (s), masses = seismic weight at the diaphragm masters"""
    R = build(key, ton='half', sfrs_only=sfrs_only); W, _ = floor_weights(key)
    b = R.b; Lx, Ly = b['nx'] * b['sx'], b['ny'] * b['sy']
    for k, m in R.masters.items():
        mm = W[k] * 1e3 / G
        ops.mass(m, mm, mm, 0, 0, 0, mm * (Lx ** 2 + Ly ** 2) / 12)
    ops.constraints('Transformation'); ops.numberer('RCM'); ops.system('UmfPack')
    ev = ops.eigen(4); T = {}
    for i, e in enumerate(ev):
        v = [abs(ops.nodeEigenvector(R.masters[R.N], i + 1, d)) for d in (1, 2)]
        d = 'x' if v[0] > v[1] else 'y'
        if max(v) > 1e-6 and d not in T:
            T[d] = 2 * math.pi / math.sqrt(e)
    ops.wipeAnalysis()
    return T


def gust_factor(Hm, wm, fn, q, beta=0.015):
    """NBC Commentary I dynamic procedure, open terrain"""
    CeH = max(1.0, (Hm / 10) ** 0.28); V = 39.2 * math.sqrt(q); VH = V * math.sqrt(CeH)
    n = 4000; xm = 914 / Hm; B = 0.0
    for i in range(n):
        x = (i + 0.5) * xm / n
        B += 1 / (1 + x * Hm / 457) / (1 + x * wm / 122) * x / (1 + x * x) ** (4 / 3) * xm / n
    B *= 4 / 3
    s = math.pi / 3 / (1 + 8 * fn * Hm / (3 * VH)) / (1 + 10 * fn * wm / VH)
    x0 = 1220 * fn / VH; F = x0 ** 2 / (1 + x0 ** 2) ** (4 / 3)
    v = fn * math.sqrt(s * F / (s * F + beta * B)); T = 3600
    gp = math.sqrt(2 * math.log(v * T)) + 0.577 / math.sqrt(2 * math.log(v * T))
    Cg = 1 + gp * math.sqrt(0.08 / CeH * (B + s * F / beta))
    return dict(Cg=Cg, B=B, s=s, F=F, gp=gp, v=v, CeH=CeH)


def wind_loads(key, T, q, Iw=1.0):
    """storey forces (N) for wind along x and y (Case A, 1.0 x specified)"""
    b = model.BUILD[key]; N = b['N']; Hm = N * H / 1000
    out = {}; info = {}
    for d, (w, dep) in (('x', (b['ny'] * b['sy'] / 1000, b['nx'] * b['sx'] / 1000)), ('y', (b['nx'] * b['sx'] / 1000, b['ny'] * b['sy'] / 1000))):
        fn = 1 / T[d]
        if fn < 1.0:
            gf = gust_factor(Hm, w, fn, q); Cg = gf['Cg']; Ce = lambda z: max(1.0, (z / 10) ** 0.28); proc = 'dynamic'
        else:
            gf = {}; Cg = 2.0; Ce = lambda z: max(0.9, (z / 10) ** 0.2); proc = 'static'
        CeL = Ce(Hm / 2)
        F = {}
        for k in range(1, N + 1):
            z = k * H / 1000; trib = H / 1000 * (0.5 if k == N else 1.0)
            p = Iw * q * Cg * (0.8 * Ce(z) + 0.5 * CeL)       # kPa, windward + leeward
            F[k] = p * w * trib * 1e3                          # N
        out[d] = F; info[d] = dict(proc=proc, fn=round(fn, 3), Cg=round(Cg, 3), V=round(sum(F.values()) / 1e3, 1), width=w,
                                   **{k: round(v, 4) for k, v in gf.items() if k != 'Cg'})
    return out, info


def S_of_T(Sa, T):
    S = dict(Sa); S[0.2] = max(Sa[0.2], Sa[0.5])
    Ts = sorted(S)
    if T <= Ts[0]: return S[Ts[0]]
    for a, b in zip(Ts, Ts[1:]):
        if T <= b:
            return S[a] + (S[b] - S[a]) * (T - a) / (b - a)
    return S[Ts[-1]] * Ts[-1] / T


def seismic_loads(key, T, Sa, RdRo, mf=False, cap=True):
    """mf: steel moment frame, Ta = 0.085 hn^0.75 and T <= 1.5 Ta; braced: Ta = 0.025 hn, T <= 2 Ta.
    cap=False: period from the model without the upper limit (deflections)"""
    b = model.BUILD[key]; N = b['N']; hn = N * H / 1000; Ta = 0.085 * hn ** 0.75 if mf else 0.025 * hn
    kT = 1.5 if mf else 2.0
    W, _ = floor_weights(key); Wt = sum(W.values())
    out = {}; info = dict(Ta=round(Ta, 3), W=round(Wt))
    for d in ('x', 'y'):
        Td = min(T[d], kT * Ta) if cap else T[d]; S = S_of_T(Sa, Td); Mv = 1.0
        V = S * Mv * Wt / RdRo[d]
        Vmin = S_of_T(Sa, 2.0) * Mv * Wt / RdRo[d]; Vmax = max(2 / 3 * max(Sa[0.2], Sa[0.5]), Sa[0.5]) * Wt / RdRo[d]
        V = min(max(V, Vmin), Vmax)
        Ft = 0.0 if Td <= 0.7 else min(0.07 * Td * V, 0.25 * V)
        sh = sum(W[k] * k for k in W)
        F = {k: ((V - Ft) * W[k] * k / sh + (Ft if k == N else 0.0)) * 1e3 for k in W}
        out[d] = F
        info[d] = dict(T_model=round(T[d], 3), T=round(Td, 3), S=round(S, 4), Mv=Mv, RdRo=RdRo[d], V=round(V), Vmin=round(Vmin), Vmax=round(Vmax),
                       Ft=round(Ft), V_W=round(V / Wt, 4))
    return out, info


# ---------------- linear unit analyses ----------------
def lat_vectors(key, Fw, Fe):
    """unit lateral load vectors {name: {k: (Fx, Fy, Mz)}} (N, N, Nmm)"""
    b = model.BUILD[key]; Bx, By = b['nx'] * b['sx'], b['ny'] * b['sy']
    v = {'W': {k: (f, 0, 0) for k, f in Fw['x'].items()}, 'Wy': {k: (0, f, 0) for k, f in Fw['y'].items()},
         'TWx': {k: (0, 0, 0.15 * By * f) for k, f in Fw['x'].items()}, 'TWy': {k: (0, 0, 0.15 * Bx * f) for k, f in Fw['y'].items()}}
    if Fe:
        v.update({'Ex': {k: (f, 0, 0) for k, f in Fe['x'].items()}, 'Ey': {k: (0, f, 0) for k, f in Fe['y'].items()},
                  'Tx': {k: (0, 0, 0.10 * By * f) for k, f in Fe['x'].items()}, 'Ty': {k: (0, 0, 0.10 * Bx * f) for k, f in Fe['y'].items()}})
    return v


def run_unit(key, grav=None, lat=None, sfrs_only=False):
    R = build(key, cases=grav if grav else None, ton='slack' if grav else 'half', sfrs_only=sfrs_only)
    if lat:
        ops.timeSeries('Linear', 9); ops.pattern('Plain', 9, 9)
        for k, (fx, fy, mz) in lat.items():
            ops.load(R.masters[k], fx, fy, 0, 0, 0, mz)
    model.solve()
    res = {}
    for e in R.elems:
        if e['kind'] == 'brace':
            res[e['tag']] = [ops.basicForce(e['tag'])[0]]
        elif e['kind'] in ('col', 'spec', 'girder', 'beam'):
            res[e['tag']] = list(ops.eleResponse(e['tag'], 'localForce'))
    corners = [R.grid[(0, 0, k)] for k in range(R.N + 1)], [R.grid[(R.b['nx'] * 2, R.b['ny'], k)] for k in range(R.N + 1)]
    disp = [[ops.nodeDisp(n)[:2] for n in c] for c in corners]
    cen = [ops.nodeDisp(R.masters[k])[:2] if k else [0.0, 0.0] for k in range(R.N + 1)]
    return R, res, disp, cen


def comb(units, f, tag):
    v = None
    for c, fc in f.items():
        if not fc: continue
        x = units[c][1][tag]
        v = [fc * a for a in x] if v is None else [a + fc * bb for a, bb in zip(v, x)]
    return v


def storey_drift(units, f, N):
    """max inter-storey drift (mm) at the two plan corners in x and y"""
    out = []
    for k in range(1, N + 1):
        m = 0.0
        for ci in (0, 1):
            for d in (0, 1):
                dv = sum(fc * (units[c][2][ci][k][d] - units[c][2][ci][k - 1][d]) for c, fc in f.items() if fc)
                m = max(m, abs(dv))
        out.append(m)
    return out


def storey_drift_cen(units, f, N, d):
    return [sum(fc * (units[c][3][k][d] - units[c][3][k - 1][d]) for c, fc in f.items() if fc) for k in range(1, N + 1)]


def col_util(e, lf, llr=1.0):
    s = SEC[e['sec']]
    P = max(0.0, lf[0]); My = max(abs(lf[4]), abs(lf[10])); Mz = max(abs(lf[5]), abs(lf[11]))
    Cr = s16_Cr(s['A'], min(s['rx'], s['ry']), e['L'])
    return P / Cr + 0.85 * My / (PHI * s['Zx'] * FY) + 0.6 * Mz / (PHI * s['Zy'] * FY)


# ---------------- design ----------------
def design(key, verbose=True):
    b = model.BUILD[key]; site = b['site']; N = b['N']; hs = H
    sp = SITES[site]; c3b = b.get('c3b')
    ten = c3b in model.TONLY
    if key in DESIGNED:
        BRSEC[key] = {(l, g): HSS[len(HSS) // 2] for l in ('px', 'py', 'c') for g in range(3)}
        if c3b == 'ebf':
            LINKSEC[key] = {g: 'W460x74' for g in range(3)}
        COLSEC[key] = {}
    seis = site == 'Vancouver'
    sysn, Rd, Ro = SFRS.get(key, ('Type LD CBF', 2.0, 1.3))
    RdRo = {'x': min(Rd * Ro, 2.6), 'y': 2.6} if seis else None
    if seis and c3b != 'ebf':
        RdRo = {'x': Rd * Ro, 'y': 2.6}
    log = []
    for it in range(10):
        T = modal(key)
        Fw, winfo = wind_loads(key, T, sp['q50'])
        Fe, einfo = seismic_loads(key, T, sp['Sa'], RdRo) if seis else (None, None)
        lv = lat_vectors(key, Fw, Fe)
        units = {c: run_unit(key, grav={c: 1.0}) for c in ('D', 'L', 'S')}
        for c, vv in lv.items():
            units[c] = run_unit(key, lat=vv)
        R = units['D'][0]
        # notional loads and U2 (wind): add 0.005 x factored gravity to the wind vectors, amplify by U2
        W, Pf = floor_weights(key)
        U2 = {}
        for d, c in (('x', 'W'), ('y', 'Wy')):
            dr = storey_drift_cen(units, {c: 1.4}, N, 0 if d == 'x' else 1)
            Vs = [sum(1.4 * Fw[d][j] for j in range(k, N + 1)) for k in range(1, N + 1)]
            Cf = [sum(Pf[j] * 1e3 for j in range(k, N + 1)) for k in range(1, N + 1)]
            U2[d] = max(1 / (1 - Cf[i] * abs(dr[i]) / (Vs[i] * hs)) for i in range(N))
        fw = {d: {k: (Fw[d][k] + 0.005 * Pf[k] * 1e3 / 1.4) * U2[d] for k in Fw[d]} for d in Fw}
        if seis:
            U2e = {}
            for d, c in (('x', 'Ex'), ('y', 'Ey')):
                dr = storey_drift_cen(units, {c: 1.0}, N, 0 if d == 'x' else 1)
                Vs = [sum(Fe[d][j] for j in range(k, N + 1)) for k in range(1, N + 1)]
                Cf = [sum((W[j]) * 1e3 for j in range(k, N + 1)) for k in range(1, N + 1)]
                U2e[d] = max(1 + Cf[i] * RdRo[d] * abs(dr[i]) / (Vs[i] * hs) for i in range(N))
            fe = {d: {k: Fe[d][k] * U2e[d] for k in Fe[d]} for d in Fe}
        else:
            fe = None
        # rescale the unit results to the amplified vectors (linear)
        sc = {'W': U2['x'], 'Wy': U2['y'], 'TWx': U2['x'], 'TWy': U2['y']}
        lv = lat_vectors(key, fw, fe)
        units.update({c: run_unit(key, lat=vv) for c, vv in lv.items()})
        # ---- load cases for brace / column envelopes ----
        lcs = []
        for g in ({'D': 1.25, 'L': 0.5}, {'D': 0.9}):
            for sx in (1, -1):
                lcs.append(('wind A', g, {'W': 1.4 * sx})); lcs.append(('wind A', g, {'Wy': 1.4 * sx}))
                for se in (1, -1):
                    lcs.append(('wind B', g, {'W': 1.05 * sx, 'TWx': 1.05 * se}))
                    lcs.append(('wind B', g, {'Wy': 1.05 * sx, 'TWy': 1.05 * se}))
                    lcs.append(('wind C', g, {'W': 1.05 * sx, 'Wy': 1.05 * se}))
        if seis:
            for sx in (1, -1):
                for se in (1, -1):
                    lcs.append(('seismic', {'D': 1.0, 'L': 0.5, 'S': 0.25}, {'Ex': sx, 'Tx': se}))
                    lcs.append(('seismic', {'D': 1.0, 'L': 0.5, 'S': 0.25}, {'Ey': sx, 'Ty': se}))
        # gravity contribution: tension-only braces carry none (slack / installed snug after dead load)
        braces = [e for e in R.elems if e['kind'] == 'brace']
        dem = {}
        for name, g, lat in lcs:
            f = dict(g, **lat)
            for e in braces:
                if e['ten']:
                    Nl = sum(fc * units[c][1][e['tag']][0] for c, fc in lat.items())
                    T_, C_ = 2 * abs(Nl), 0.0
                else:
                    Nn = sum(fc * (units[c][1][e['tag']][0] * (llr_L(e) if c == 'L' else 1)) for c, fc in f.items())
                    T_, C_ = max(0, Nn), max(0, -Nn)
                if key not in DESIGNED: continue
                d = dem.setdefault((e['line'], e['grp']), dict(C=0, T=0, L=0, ten=e['ten'], case=''))
                if C_ > d['C']: d['C'] = C_; d['caseC'] = name
                if T_ > d['T']: d['T'] = T_; d['caseT'] = name
                d['L'] = max(d['L'], e['L'])
        new = {}
        for lg, d in dem.items():
            lim_kl = 300 if d['ten'] else (200 if seis else 200)
            new[lg] = next(n for n in HSS if s16_Cr(SEC[n]['A'], SEC[n]['r'], d['L']) >= d['C'] and PHI * SEC[n]['A'] * FY >= d['T']
                           and d['L'] / SEC[n]['r'] <= lim_kl and (not seis or bt_ok(n, 375)))
        # ---- E2 links ----
        links = {}
        if c3b == 'ebf':
            for e in [e for e in R.elems if e.get('link')]:
                pass
            lk = [e for e in R.elems if e.get('link')]
            for g in range(3):
                Vf = 0.0
                for name, gg, lat in lcs:
                    if name != 'seismic' and name != 'wind A': continue
                    f = dict(gg, **lat)
                    for e in lk:
                        if min(2, (round(R.nodes[e['n1']][2] / H) - 1) * 3 // N) != g: continue
                        lf = comb(units, f, e['tag'])
                        Vf = max(Vf, abs(lf[2]), abs(lf[8]))
                ok = [x for x in LINKS if PHI * 0.55 * SEC[x]['w'] * SEC[x]['d'] * FY >= Vf and
                      model.EBF_E <= 1.6 * SEC[x]['Zx'] / (0.55 * SEC[x]['w'] * SEC[x]['d'])]
                sec = next((x for x in ok if beam_outside_link(x)['u'] <= 1.0), None) or min(ok, key=lambda x: beam_outside_link(x)['u'])
                links[g] = dict(sec=sec, Vf=Vf)
                # EBF braces: capacity-designed for the link probable shear 1.3 Ry Vp (S16 27.7)
                Pb = beam_outside_link(sec)['Pb']; Lb = math.hypot(H, 6000 - model.EBF_E)
                cur = new.get(('c', g))
                cand = next(n for n in HSS if s16_Cr(SEC[n]['A'], SEC[n]['r'], Lb) >= Pb and bt_ok(n, 375) and Lb / SEC[n]['r'] <= 200)
                if cur is None or SEC[cand]['A'] > SEC[cur]['A']:
                    new[('c', g)] = cand
        # ---- columns: envelope + capacity design (seismic) ----
        cols = [e for e in R.elems if e['kind'] in ('col', 'spec')]
        cdem = {}
        for e in cols:
            i, j, k = e['grid']; gk = (i, j, min(2, (k - 1) * 3 // N))
            u = 0.0; ug = 0.0
            for name, g, lat in lcs + [('gravity', {'D': 1.25, 'L': 1.5, 'S': 1.0}, {})]:
                f = dict(g, **lat)
                lf = [0.0] * 12
                for c, fc in f.items():
                    x = units[c][1][e['tag']]
                    m = llr_col(R, e) if c == 'L' else 1.0
                    lf = [a + fc * m * bb for a, bb in zip(lf, x)]
                lf[0] = lf[0]
                uu = col_util(e, lf)
                if name == 'gravity': ug = uu
                else: u = max(u, uu)
            cdem[e['tag']] = (gk, max(u, ug), u > 1.0 and u > ug)
        log.append(dict(it=it, T=T, br={f'{l}{g}': n for (l, g), n in new.items()}, links={g: v['sec'] for g, v in links.items()}))
        if verbose: print(key, 'it', it, 'T', {d: round(v, 2) for d, v in T.items()}, log[-1]['br'], log[-1]['links'], flush=True)
        changed = False
        if key in DESIGNED:
            if new != BRSEC[key]: BRSEC[key] = new; changed = True
            for t, (gk, u, lat_gov) in cdem.items():   # lateral cases overstress a column group: next W310
                if lat_gov and not (gk[:2] == (b['nx'] // 2, b['ny'] // 2) and gk[2] == 0 and False):
                    cur = COLSEC[key].get(gk) or model.col_section(key, 1 + gk[2] * N // 3 + (1 if gk[2] == 0 else 0), gk[0], gk[1], dict(b))
                    nxt = COLS[min(len(COLS) - 1, COLS.index(cur) + 1)] if cur in COLS else None
                    if nxt and nxt != cur and COLSEC[key].get(gk) != nxt:
                        COLSEC[key][gk] = nxt; changed = True
            if c3b == 'ebf':
                nl = {g: v['sec'] for g, v in links.items()}
                if nl != LINKSEC[key]: LINKSEC[key].update(nl); changed = True
        if not changed:
            break
    # ---------------- summary ----------------
    S = dict(key=key, site=site, layout=c3b, system=sysn if seis else 'wind bracing (tension-only)' if ten else
             'braces (tension and compression), wind design', hazard=sp, T=T, wind=winfo, U2_wind=U2)
    # SLS wind drift (Iw = 0.75)
    dW = max(max(storey_drift(units, {'W': 0.75 / U2['x']}, N)), max(storey_drift(units, {'Wy': 0.75 / U2['y']}, N)))
    S['wind_drift'] = dict(max=round(dW / hs, 6), ratio=round(hs / max(dW, 1e-9)), limit='h/500', ok=dW / hs <= 1 / 500)
    if seis:
        S['seismic'] = einfo; S['U2_seismic'] = U2e
        de = {d: max(storey_drift(units, {c: 1.0, t: 1.0}, N)) * RdRo[d] for d, c, t in (('x', 'Ex', 'Tx'), ('y', 'Ey', 'Ty'))}
        S['seismic_drift'] = {d: dict(ratio=round(v / hs, 5), limit=0.025, ok=v / hs <= 0.025) for d, v in de.items()}
        # torsional sensitivity B = max(delta_max / delta_ave) under the torsion-included case
        Bt = {}
        for d, c, t in (('x', 'Ex', 'Tx'), ('y', 'Ey', 'Ty')):
            ii = 0 if d == 'x' else 1; bm = 0
            for k in range(1, N + 1):
                a = [sum(fc * (units[cc][2][ci][k][ii] - units[cc][2][ci][k - 1][ii]) for cc, fc in {c: 1, t: 1}.items()) for ci in (0, 1)]
                if abs(sum(a)) > 0: bm = max(bm, max(abs(x) for x in a) / (abs(sum(a)) / 2))
            Bt[d] = round(bm, 3)
        S['torsion_B'] = Bt
    # brace table
    S['braces'] = {f'{l}{g}': dict(sec=BRSEC.get(key, {}).get((l, g)) or model.brace_sec(key, model.BUILD[key], *( ((1, 0), (2, 0)) if l == 'px' else ((0, 1), (0, 2)) if l == 'py' else ((1, 2), (2, 2)) ), 1 + g * 4),
                                   C=round(d['C'] / 1e3), T=round(d['T'] / 1e3), L=round(d['L']), ten=d['ten'], caseC=d.get('caseC', ''), caseT=d.get('caseT', ''))
                   for (l, g), d in sorted(dem.items())} if dem else {}
    if not dem:   # S01: check only
        chk = {}
        for name, g, lat in lcs:
            f = dict(g, **lat)
            for e in braces:
                Nn = sum(fc * units[c][1][e['tag']][0] for c, fc in f.items())
                s = SEC[e['sec']]; u = (-Nn / s16_Cr(s['A'], s['r'], e['L'])) if Nn < 0 else Nn / (PHI * s['A'] * FY)
                key2 = f"{e['line']}{e['grp']}"
                if u > chk.get(key2, dict(u=0))['u']:
                    chk[key2] = dict(sec=e['sec'], u=round(u, 3), N=round(Nn / 1e3), case=name)
        S['brace_check'] = chk
    for lg, d in S['braces'].items():
        s = SEC[d['sec']]; L = d['L']
        d['Cr'] = round(s16_Cr(s['A'], s['r'], L) / 1e3); d['Tr'] = round(PHI * s['A'] * FY / 1e3); d['KLr'] = round(L / s['r'])
        d['u'] = round(max(d['C'] / max(d['Cr'], 1e-9) if not d['ten'] else 0, d['T'] / d['Tr']), 3)
    # column utilizations (envelope), worst per group, and C3 storey 1
    cg = {}
    for t, (gk, u, _) in cdem.items():
        if u > cg.get(gk, 0): cg[gk] = u
    ic, jc = model.BUILD[key]['nx'] // 2, model.BUILD[key]['ny'] // 2
    c3e = next(e for e in cols if e['kind'] == 'spec')
    S['c3_envelope'] = round(cdem[c3e['tag']][1], 3)
    S['col_max'] = round(max(u for (gk, u, _) in cdem.values() if gk[:2] != (ic, jc) or gk[2] > 0), 3)
    S['col_upsized'] = {f'{i},{j},{g}': v for (i, j, g), v in COLSEC.get(key, {}).items()}
    # ---- capacity design ----
    if seis:
        S['capacity'] = capacity(key, R, units, links, RdRo)
    if c3b == 'ebf':
        S['links'] = {g: link_check(key, v['sec'], v['Vf'], de['x'] / hs / RdRo['x']) for g, v in links.items()}
    S['iterations'] = log
    return S


def llr_L(e):
    return 1.0


def llr_col(R, e):
    i, j, k = e['grid']; b = R.b
    fx = 0.5 if i in (0, b['nx']) else 1.0; fy = 0.5 if j in (0, b['ny']) else 1.0
    B = b['sx'] * b['sy'] / 1e6 * fx * fy * (R.N - k)
    return min(1.0, 0.3 + math.sqrt(9.8 / B)) if B > 20 else 1.0


def link_check(key, sec, Vf, theta_e):
    s = SEC[sec]; e = model.EBF_E; Vp = 0.55 * s['w'] * s['d'] * FY; Mp = s['Zx'] * FY
    Rd, Ro = 4.0, 1.5
    gam = 6000 / e * theta_e * 2.6        # inelastic drift = elastic x Rd Ro used for the X direction (2.6)
    return dict(sec=sec, e=e, Vf=round(Vf / 1e3), phiVp=round(PHI * Vp / 1e3), u=round(Vf / (PHI * Vp), 3),
                e_lim=round(1.6 * Mp / Vp), shear_link=e <= 1.6 * Mp / Vp, Vu=round(1.3 * RY * Vp / 1e3),
                gamma=round(gam, 4), gamma_ok=gam <= 0.08)


def capacity(key, R, units, links, RdRo):
    """capacity-design demands on C3 (storey 1) and on the braces' beams / columns; reports, does not resize C3"""
    b = R.b; N = b['N']; c3b = b.get('c3b'); out = {}
    cols = {e['grid']: e for e in R.elems if e['kind'] in ('col', 'spec')}
    ic, jc = b['nx'] // 2, b['ny'] // 2
    g0 = {'D': 1.0, 'L': 0.5, 'S': 0.25}
    c3 = cols[(ic, jc, 1)]; s = SEC[c3['sec']]
    Cr = s16_Cr(s['A'], min(s['rx'], s['ry']), c3['L']); Mr = PHI * s['Zx'] * FY
    lfg = [0.0] * 12
    for c, fc in g0.items():
        m = llr_col(R, c3) if c == 'L' else 1.0
        lfg = [a + fc * m * x for a, x in zip(lfg, units[c][1][c3['tag']])]
    # (a) analysis with Rd Ro = 1.3
    best = None
    for sx in (1, -1):
        for se in (1, -1):
            f = {'Ex': sx * RdRo['x'] / 1.3, 'Tx': se * RdRo['x'] / 1.3}
            lf = [a + sum(fc * units[c][1][c3['tag']][i] for c, fc in f.items()) for i, a in enumerate(lfg)]
            P = lf[0]; M = max(abs(lf[4]), abs(lf[10]))
            u = max(0, P) / Cr + 0.85 * M / Mr
            if best is None or u > best['u']:
                best = dict(P=round(P / 1e3), M=round(M / 1e6, 1), u=round(u, 3))
    out['c3_RdRo13'] = best
    Pg = lfg[0]
    if c3b in ('diag', 'chevron'):
        # (b) brace probable resistances
        sumv = 0.0
        for e in R.elems:
            if e['kind'] != 'brace' or e['line'] != 'c': continue
            if c3b == 'diag':
                s_ = SEC[e['sec']]; Tu = s_['A'] * RYFY; Cu = min(Tu, 1.2 * s16_Cr(s_['A'], s_['r'], e['L'], RYFY) / PHI)
                sin = H / e['L']
                sumv += 0.5 * (Tu - 0.2 * Tu) * sin    # post-buckling unbalance, per brace pair at C3 (counted once per pair)
        Pcap = Pg + sumv
        out['c3_brace_capacity'] = dict(P=round(Pcap / 1e3), u=round(max(0, Pcap) / Cr, 3))
        Pd = min(Pcap, best['P'] * 1e3) if c3b == 'diag' else best['P'] * 1e3
        out['c3_design'] = dict(P=round(Pd / 1e3), u=round(max(best['u'], 0) if Pd == best['P'] * 1e3 else Pd / Cr, 3),
                                basis='lesser of brace probable resistances and Rd Ro = 1.3 analysis')
    if c3b == 'ebf':
        sec = links[0]['sec']; sl = SEC[sec]; Vp = 0.55 * sl['w'] * sl['d'] * FY
        Mu = 1.15 * RY * Vp * model.EBF_E / 2          # link end moment at the column face, 1.15 Ry Vp
        Mcol = Mu                                       # two links (one each side, same sense) shared by the columns above and below
        u_cap = max(0, Pg) / Cr + 0.85 * Mcol / Mr
        out['c3_link_capacity'] = dict(P=round(Pg / 1e3), M=round(Mcol / 1e6, 1), u=round(u_cap, 3))
        u_d = min(u_cap, best['u'])
        out['c3_design'] = dict(u=round(u_d, 3), basis='lesser of 1.15 Ry Vp link forces and Rd Ro = 1.3 analysis')
        # brace and beam outside the link at 1.3 Ry Vp (storey group 1-4)
        bo = beam_outside_link(sec)
        bsec = BRSEC[key][('c', 0)]; sb = SEC[bsec]; Lb = math.hypot(H, 6000 - model.EBF_E)   # storeys 1-4
        out['brace_capacity'] = dict(sec=bsec, Pu=round(bo['Pb'] / 1e3), Cr=round(s16_Cr(sb['A'], sb['r'], Lb) / 1e3),
                                     u=round(bo['Pb'] / s16_Cr(sb['A'], sb['r'], Lb), 3))
        out['beam_outside_link'] = dict(sec=sec, Cf=round(bo['Cf'] / 1e3), Mf=round(bo['Mf'] / 1e6), u=round(bo['u'], 3))
    return out


def save(designs):
    d = json.load(open(model.DESIGN_FILE)) if os.path.exists(model.DESIGN_FILE) else {}
    for k in designs:
        if k not in DESIGNED: continue
        d[k] = dict(brsec={f'{l}{g}': v for (l, g), v in BRSEC[k].items()}, girder=GIRDER_C3.get(k),
                    links={str(g): v for g, v in LINKSEC.get(k, {}).items()} or None,
                    cols={f'{i},{j},{g}': v for (i, j, g), v in COLSEC.get(k, {}).items()} or None)
    json.dump(d, open(model.DESIGN_FILE, 'w'), indent=1)


def lat_tables(key, S):
    """storey forces for model.apply_loads (ambient unit cases W, Wy, Ex, Ey, Tx, Ty), with notional loads and U2"""
    b = model.BUILD[key]; sp = SITES[b['site']]
    T = S['T']; Fw, _ = wind_loads(key, T, sp['q50']); W, Pf = floor_weights(key)
    U2 = S['U2_wind']
    o = {'W': {k: (Fw['x'][k] + 0.005 * Pf[k] * 1e3 / 1.4) * U2['x'] for k in Fw['x']},
         'Wy': {k: (Fw['y'][k] + 0.005 * Pf[k] * 1e3 / 1.4) * U2['y'] for k in Fw['y']}}
    if 'seismic' in S:
        sysn, Rd, Ro = SFRS.get(key, ('', 2.0, 1.3))
        RdRo = {d: S['seismic'][d]['RdRo'] for d in ('x', 'y')}
        Fe, _ = seismic_loads(key, T, sp['Sa'], RdRo); U2e = S['U2_seismic']
        By = b['ny'] * b['sy']; Bx = b['nx'] * b['sx']
        o.update({'Ex': {k: f * U2e['x'] for k, f in Fe['x'].items()}, 'Ey': {k: f * U2e['y'] for k, f in Fe['y'].items()},
                  'Tx': {k: 0.1 * By * f * U2e['x'] for k, f in Fe['x'].items()}, 'Ty': {k: 0.1 * Bx * f * U2e['y'] for k, f in Fe['y'].items()}})
    return o


MFG = ['W410x60', 'W460x74', 'W530x101', 'W610x125', 'W690x170', 'W760x196']


def design_mf(key, verbose=True):
    """S2 (Winnipeg, check as built) and S2E (Vancouver, CSA S16 Type LD MRF, designed):
    NBC 2020 ELF + wind envelope, drift (2.5 % hs with Rd Ro), girder and column strength, strong-column / weak-beam
    sum(M'pc) >= sum(M'pb) at every joint in both directions (M'pc = 1.18 phi Mpc (1 - Cf/(phi A Fy)) <= phi Mpc,
    M'pb = 1.1 Ry Mp), panel-zone shear (X frames, strong-axis joints) reported."""
    b = model.BUILD[key]; site = b['site']; N = b['N']; sp = SITES[site]; design = key == 'S2E'
    Rd, Ro = (2.0, 1.3) if design else (3.5, 1.5) if key == 'S2E_R' else (1.5, 1.3)
    sysn = ('Type LD MRF (CSA S16 27.4)' if design else
            'Type MD MRF (CSA S16 27.3), S2E revised: sections from designs.py, check only' if key == 'S2E_R' else
            'moment frame, conventional construction (Rd 1.5, Ro 1.3), check only')
    RdRo = {'x': Rd * Ro, 'y': Rd * Ro}
    if design:
        MFSEC[key] = {g: 'W410x60' for g in range(3)}; COLSEC[key] = {}
    ic, jc = b['nx'] // 2, b['ny'] // 2
    for it in range(12):
        T = modal(key)
        Fw, winfo = wind_loads(key, T, sp['q50'])
        Fe, einfo = seismic_loads(key, T, sp['Sa'], RdRo, mf=True)
        Fd, _ = seismic_loads(key, T, sp['Sa'], RdRo, mf=True, cap=False)       # for drift
        W, Pf = floor_weights(key)
        lv = lat_vectors(key, Fw, Fe)
        units = {c: run_unit(key, grav={c: 1.0}) for c in ('D', 'L', 'S')}
        for c, vv in lv.items():
            units[c] = run_unit(key, lat=vv)
        R = units['D'][0]
        # P-delta (seismic) and drift
        U2e = {}; drift = {}
        for d, c, t in (('x', 'Ex', 'Tx'), ('y', 'Ey', 'Ty')):
            dr = storey_drift_cen(units, {c: 1.0}, N, 0 if d == 'x' else 1)
            Vs = [sum(Fe[d][j] for j in range(k, N + 1)) for k in range(1, N + 1)]
            Cf = [sum(W[j] * 1e3 for j in range(k, N + 1)) for k in range(1, N + 1)]
            U2e[d] = max(1 + Cf[i] * RdRo[d] * abs(dr[i]) / (Vs[i] * H) for i in range(N))
            sc = sum(Fd[d].values()) / sum(Fe[d].values())
            drift[d] = max(storey_drift(units, {c: sc * U2e[d], t: sc * U2e[d]}, N)) * RdRo[d] / H
        U2w = {}
        for d, c in (('x', 'W'), ('y', 'Wy')):
            dr = storey_drift_cen(units, {c: 1.4}, N, 0 if d == 'x' else 1)
            Vs = [sum(1.4 * Fw[d][j] for j in range(k, N + 1)) for k in range(1, N + 1)]
            Cf = [sum(Pf[j] * 1e3 for j in range(k, N + 1)) for k in range(1, N + 1)]
            U2w[d] = max(1 / (1 - Cf[i] * abs(dr[i]) / (Vs[i] * H)) for i in range(N))
        dW = max(max(storey_drift(units, {'W': 0.75}, N)), max(storey_drift(units, {'Wy': 0.75}, N))) / H
        g0 = {'D': 1.0, 'L': 0.5, 'S': 0.25}
        lcs = [('gravity', {'D': 1.25, 'L': 1.5, 'S': 1.0}, {})]
        for g in ({'D': 1.25, 'L': 0.5}, {'D': 0.9}):
            for sx in (1, -1):
                lcs += [('wind', g, {'W': 1.4 * sx * U2w['x']}), ('wind', g, {'Wy': 1.4 * sx * U2w['y']})]
        for sx in (1, -1):
            for se in (1, -1):
                lcs += [('seismic', g0, {'Ex': sx * U2e['x'], 'Tx': se * U2e['x']}), ('seismic', g0, {'Ey': sx * U2e['y'], 'Ty': se * U2e['y']})]
        def lfc(e, f):
            lf = [0.0] * 12
            for c, fc in f.items():
                m = llr_col(R, e) if (c == 'L' and e['kind'] in ('col', 'spec')) else (0.82 if c == 'L' else 1.0)
                lf = [a + fc * m * x for a, x in zip(lf, units[c][1][e['tag']])]
            return lf
        cols = [e for e in R.elems if e['kind'] in ('col', 'spec')]
        gird = [e for e in R.elems if e['kind'] in ('girder', 'beam') and e.get('ends')]
        ugr = {g: 0.0 for g in range(3)}; ucol = {}; Pmax = {}
        for name, g, lat in lcs:
            f = dict(g, **lat)
            for e in gird:
                k = round(R.nodes[e['n1']][2] / H); gg = min(2, (k - 1) * 3 // N)
                lf = lfc(e, f); s_ = SEC[SEC[e['sec']].get('bare', e['sec'])]
                ugr[gg] = max(ugr[gg], max(abs(lf[4]), abs(lf[10])) / (PHI * s_['Zx'] * FY))
            for e in cols:
                lf = lfc(e, f); i, j, k = e['grid']; gk = (i, j, min(2, (k - 1) * 3 // N))
                u = col_util(e, lf)
                if e['kind'] != 'spec':
                    ucol[gk] = max(ucol.get(gk, 0), u)
                else:
                    ucol['C3'] = max(ucol.get('C3', 0), u)
                if name == 'seismic':
                    Pmax[e['grid']] = max(Pmax.get(e['grid'], 0), lf[0])
        # strong column / weak beam at every joint below the roof
        colg = {e['grid']: e for e in cols}
        scwb = {}; worst = {}
        for (i, j, k), e in colg.items():
            if k >= N: continue
            up = colg.get((i, j, k + 1))
            if not up: continue
            node = e['n2']
            for d, Zc, axis in (('x', 'Zx', 0), ('y', 'Zy', 1)):
                Mpc = 0.0
                for c_ in (e, up):
                    s_ = SEC[c_['sec']]; Cy = PHI * s_['A'] * FY; Cf_ = max(0.0, Pmax.get(c_['grid'], 0))
                    Mpc += min(1.18 * PHI * s_[Zc] * FY * (1 - Cf_ / Cy), PHI * s_[Zc] * FY)
                Mpb = 0.0
                for gb in gird:
                    if node in gb['ends']:
                        a_, b_ = R.nodes[gb['ends'][0]], R.nodes[gb['ends'][1]]
                        along = 0 if abs(a_[0] - b_[0]) > 1 else 1
                        if along == axis:
                            Mpb += 1.1 * RY * SEC[SEC[gb['sec']].get('bare', gb['sec'])]['Zx'] * FY
                if Mpb:
                    r = Mpc / Mpb; gk = (i, j, min(2, (k - 1) * 3 // N))
                    scwb[(i, j, k, d)] = r
                    if d == 'x':   # enforced for the strong-axis (X) frames; weak-axis Y joints are reported only
                        worst[gk] = min(worst.get(gk, 9), r)
        # panel zone (X frames): Vf = sum 1.1 Ry Mp / db - Vc, resistance 0.55 phi Fy dc w (S16 27.2.4.1 form)
        pz = {}
        for (i, j, k), e in colg.items():
            if k >= N or (i, j, k + 1) not in colg: continue
            nb = sum(1 for gb in gird if e['n2'] in gb['ends'] and abs(R.nodes[gb['ends'][0]][0] - R.nodes[gb['ends'][1]][0]) > 1)
            gs = SEC[MFSEC.get(key, {}).get(min(2, (k - 1) * 3 // N), 'W410x60')]; cs = SEC[e['sec']]
            Vf = nb * 1.1 * RY * gs['Zx'] * FY / gs['d']; Vr = 0.55 * PHI * FY * cs['d'] * cs['w']
            pz[(i, j, k)] = Vf / Vr
        info = dict(it=it, T={d: round(v, 3) for d, v in T.items()}, drift={d: round(v, 4) for d, v in drift.items()},
                    ugir={g: round(v, 3) for g, v in ugr.items()}, ucol=round(max(v for k_, v in ucol.items() if k_ != 'C3'), 3),
                    scwb=round(min(scwb.values()), 3), mf=dict(MFSEC.get(key, {})))
        if verbose: print(key, info, flush=True)
        if not design:
            break
        changed = False
        for g in range(3):   # girders: drift and strength
            dfail = max(drift.values()) > 0.025
            if (dfail or ugr[g] > 1.0) and MFSEC[key][g] != MFG[-1]:
                MFSEC[key][g] = MFG[MFG.index(MFSEC[key][g]) + 1]; changed = True
        if not changed:   # columns: strength and SCWB (C3 storey 1 stays W310x97)
            for gk in set(list(worst) + [k_ for k_ in ucol if k_ != 'C3']):
                if (worst.get(gk, 9) < 1.0 or ucol.get(gk, 0) > 1.0) and not (gk[:2] == (ic, jc) and gk[2] == 0 and False):
                    cur = COLSEC[key].get(gk) or model.col_section(key, 1 + gk[2] * N // 3 + (1 if gk[2] == 0 else 0), gk[0], gk[1], dict(b))
                    if cur in COLS and cur != COLS[-1]:
                        COLSEC[key][gk] = COLS[COLS.index(cur) + 1]; changed = True
        if not changed:
            break
    S = dict(key=key, site=site, layout=None, system=sysn, hazard=sp, T=T, wind=winfo, U2_wind=U2w,
             wind_drift=dict(max=round(dW, 6), ratio=round(1 / max(dW, 1e-9)), limit='h/500', ok=dW <= 1 / 500),
             seismic=einfo, U2_seismic=U2e, seismic_drift={d: dict(ratio=round(v, 5), limit=0.025, ok=v <= 0.025) for d, v in drift.items()},
             girders={str(g): dict(sec=MFSEC.get(key, {}).get(g, 'W410x60'), u=round(ugr[g], 3)) for g in range(3)},
             col_max=info['ucol'], c3_envelope=round(ucol.get('C3', 0), 3),
             scwb=dict(min=round(min(scwb.values()), 3), min_x=round(min(v for k_, v in scwb.items() if k_[3] == 'x'), 3),
                       min_y=round(min(v for k_, v in scwb.items() if k_[3] == 'y'), 3),
                       c3_joint=round(min(v for k_, v in scwb.items() if k_[:3] == (ic, jc, 1)), 3)),
             panel_zone=dict(max=round(max(pz.values()), 3), c3=round(pz.get((ic, jc, 1), 0), 3), note='0.55 phi Fy dc w; > 1 needs doubler plates'),
             col_upsized={f'{i},{j},{g}': v for (i, j, g), v in COLSEC.get(key, {}).items()}, braces={}, iterations=it + 1)
    return S



# ---------------- S2E: CSA S16-24 Type LD MRF with the C3 gridlines outside the SFRS ----------------
FLANGE = model.FLANGE   # flange b, t (mm) for the S16 Table 1 classes

def sec_class(n, Cf=0.0):
    """CSA S16 Table 1 class of a W shape in compression + strong-axis bending (flange b/t on half the flange, web h/w with
    the axial-load reduction); returns (class, flange b/t, flange class)"""
    bf, tf = FLANGE[n]; s = SEC[n]; r = math.sqrt(FY); bt = bf / 2 / tf
    fl = 1 if bt <= 145 / r else 2 if bt <= 170 / r else 3 if bt <= 200 / r else 4
    ht = (s['d'] - 2 * tf) / s['w']; a = max(0.0, Cf) / (PHI * s['A'] * FY)
    wc = 1 if ht <= 1100 / r * (1 - 0.39 * a) else 2 if ht <= 1700 / r * (1 - 0.61 * a) else 3 if ht <= 1900 / r * (1 - 0.65 * a) else 4
    return max(fl, wc), bt, fl


def col_util_cls(e, lf):
    """beam-column check by section class: Class 1/2 as col_util (Z, 0.85 / 0.6 coefficients); Class 3 with the elastic
    section moduli and unit coefficients (S16 13.8.2/13.8.3 simplified, U1 = 1, sway effects in the U2-amplified loads)"""
    s = SEC[e['sec']]; P = max(0.0, lf[0]); Mx = max(abs(lf[4]), abs(lf[10])); My = max(abs(lf[5]), abs(lf[11]))
    if sec_class(e['sec'], P)[0] <= 2:
        return col_util(e, lf)
    bf, _ = FLANGE[e['sec']]; Sy = s['Iy'] / (bf / 2)
    Cr = s16_Cr(s['A'], min(s['rx'], s['ry']), e['L']); Crs = PHI * s['A'] * FY
    m = Mx / (PHI * s['Sx'] * FY) + My / (PHI * Sy * FY)
    return max(P / Cr + m, P / Crs + m)


MFC = ['W310x118', 'W310x143', 'W310x179', 'W310x226', 'W310x253', 'W310x283']


def design_lmrf(key='S2E', verbose=True):
    """S2E, Vancouver, CSA S16-24 Type LD MRF (27.4), Rd 2.0, Ro 1.3, every beam-to-column connection moment-resisting.
    C3 (W310x97, Class 3: flange b/2t 9.9 > 170/sqrt(Fy)) cannot be an LD MRF column (27.4.2.1), so the two gridlines through
    C3 are not part of the SFRS.  SFRS = X frames on the other four gridlines (strong-axis columns) and Y frames on the other
    four gridlines (weak-axis columns), designed on a model with the gridline-C3 beam-end moments released (they carry none of
    the seismic load).  Checks per iteration:
      drift (SFRS model, Fd from the model period without the cap, x U2, x RdRo) <= 2.5 % hs;
      SFRS beams (X girders, Y beams, sized separately) phi Mp >= Mf, Class 1;
      SFRS columns: strength; Class 1, or Class 2 where strong column / weak beam applies (27.4.2.1), top-storey groups Class 1;
      strong column / weak beam at every SFRS joint below the roof, both directions (sum M'pc >= sum 1.1 Ry Mpb, 27.4.2.2);
      members on the C3 gridlines (27.1.4): gravity 1.0D+0.5L+0.25S plus the forces at the design drift RdRo x elastic drift,
      from the full model (moment connections) scaled to the SFRS-model drift: factor RdRo x (Fd/Fe) x U2 x max_k(drift_SFRS/drift_full).
    Panel zones of the SFRS X joints reported with the doubler-plate thickness."""
    b = model.BUILD[key]; site = b['site']; N = b['N']; sp = SITES[site]
    Rd, Ro = 2.0, 1.3; RdRo = {'x': Rd * Ro, 'y': Rd * Ro}
    ic, jc = b['nx'] // 2, b['ny'] // 2
    MFSEC[key] = {g: 'W410x60' for g in range(3)}; MFSEC_Y[key] = {g: 'W410x60' for g in range(3)}; COLSEC[key] = {}
    grp = lambda k: min(2, (k - 1) * 3 // N)
    def colsec(i, j, g):
        return COLSEC[key].get((i, j, g)) or model.col_section(key, 1 + g * N // 3 + (1 if g == 0 else 0), i, j, dict(b))
    log = []
    for it in range(60):
        Tf = modal(key); Ts = modal(key, sfrs_only=True)
        Fw, winfo = wind_loads(key, Tf, sp['q50'])
        Fe, einfo = seismic_loads(key, Tf, sp['Sa'], RdRo, mf=True)                 # forces: full-model period (shorter), capped
        Fd, _ = seismic_loads(key, Ts, sp['Sa'], RdRo, mf=True, cap=False)          # drift: SFRS-model period, no cap
        W, Pf = floor_weights(key)
        lv = lat_vectors(key, Fw, Fe)
        units = {c: run_unit(key, grav={c: 1.0}) for c in ('D', 'L', 'S')}
        for c, vv in lv.items():
            if c in ('Ex', 'Ey', 'Tx', 'Ty'):
                units[c] = run_unit(key, lat=vv, sfrs_only=True)
                units['f' + c] = run_unit(key, lat=vv)
            else:
                units[c] = run_unit(key, lat=vv)
        R = units['D'][0]
        assert [(e['tag'], e['sec']) for e in R.elems] == [(e['tag'], e['sec']) for e in units['Ex'][0].elems]
        U2e, drift, sc, rcomp, cfac = {}, {}, {}, {}, {}
        for d, c, t in (('x', 'Ex', 'Tx'), ('y', 'Ey', 'Ty')):
            ax = 0 if d == 'x' else 1
            dr = storey_drift_cen(units, {c: 1.0}, N, ax); drf = storey_drift_cen(units, {'f' + c: 1.0}, N, ax)
            Vs = [sum(Fe[d][j] for j in range(k, N + 1)) for k in range(1, N + 1)]
            Cf = [sum(W[j] * 1e3 for j in range(k, N + 1)) for k in range(1, N + 1)]
            U2e[d] = max(1 + Cf[i] * RdRo[d] * abs(dr[i]) / (Vs[i] * H) for i in range(N))
            sc[d] = sum(Fd[d].values()) / sum(Fe[d].values())
            drift[d] = max(storey_drift(units, {c: sc[d] * U2e[d], t: sc[d] * U2e[d]}, N)) * RdRo[d] / H
            rcomp[d] = max(abs(a) / abs(f) for a, f in zip(dr, drf))
            cfac[d] = RdRo[d] * sc[d] * U2e[d] * rcomp[d]
        U2w = {}
        for d, c in (('x', 'W'), ('y', 'Wy')):
            dr = storey_drift_cen(units, {c: 1.4}, N, 0 if d == 'x' else 1)
            Vs = [sum(1.4 * Fw[d][j] for j in range(k, N + 1)) for k in range(1, N + 1)]
            Cf = [sum(Pf[j] * 1e3 for j in range(k, N + 1)) for k in range(1, N + 1)]
            U2w[d] = max(1 / (1 - Cf[i] * abs(dr[i]) / (Vs[i] * H)) for i in range(N))
        dW = max(max(storey_drift(units, {'W': 0.75}, N)), max(storey_drift(units, {'Wy': 0.75}, N))) / H
        g0 = {'D': 1.0, 'L': 0.5, 'S': 0.25}
        lcs = [('gravity', {'D': 1.25, 'L': 1.5, 'S': 1.0}, {}), ('gravity', {'D': 1.25, 'L': 1.0, 'S': 1.5}, {}), ('gravity', {'D': 1.4}, {})]
        for g in ({'D': 1.25, 'L': 0.5}, {'D': 0.9}):
            for sx in (1, -1):
                lcs += [('wind', g, {'W': 1.4 * sx * U2w['x']}), ('wind', g, {'Wy': 1.4 * sx * U2w['y']})]
        for sx in (1, -1):
            for se in (1, -1):
                lcs += [('seismic', g0, {'Ex': sx * U2e['x'], 'Tx': se * U2e['x']}), ('seismic', g0, {'Ey': sx * U2e['y'], 'Ty': se * U2e['y']})]
                lcs += [('compat_x', g0, {'fEx': sx * cfac['x'], 'fTx': se * cfac['x']}), ('compat_y', g0, {'fEy': sx * cfac['y'], 'fTy': se * cfac['y']})]
        def lfc(e, f):
            lf = [0.0] * 12
            for c, fc in f.items():
                m = llr_col(R, e) if (c == 'L' and e['kind'] in ('col', 'spec')) else (0.82 if c == 'L' else 1.0)
                lf = [a + fc * m * x for a, x in zip(lf, units[c][1][e['tag']])]
            return lf
        cols = [e for e in R.elems if e['kind'] in ('col', 'spec')]
        gird = [e for e in R.elems if e['kind'] in ('girder', 'beam') and e.get('ends')]
        def bdir(e):
            a_, b_ = R.nodes[e['ends'][0]], R.nodes[e['ends'][1]]
            return 'x' if abs(a_[0] - b_[0]) > 1 else 'y'
        def b_sfrs(e):   # beam on a SFRS gridline
            a_ = R.nodes[e['ends'][0]]
            return round(a_[1] / b['sy']) != jc if bdir(e) == 'x' else round(a_[0] / b['sx']) != ic
        c3stack = lambda e: e['grid'][:2] == (ic, jc)
        def compat_dirs(e):   # directions in which a column is not part of the SFRS
            i, j, _ = e['grid']
            return {'compat_x', 'compat_y'} if (i, j) == (ic, jc) else ({'compat_x'} if j == jc else set()) | ({'compat_y'} if i == ic else set())
        ugb = {(d, g): 0.0 for d in 'xy' for g in range(3)}; ugb_c = {}; ucol = {}; Pmax = {}; c3 = {}; ucomp = {}
        for name, g, lat in lcs:
            f = dict(g, **lat); comp = name.startswith('compat')
            for e in gird:
                k = round(R.nodes[e['n1']][2] / H); d = bdir(e); s_ = SEC[SEC[e['sec']].get('bare', e['sec'])]
                lf = lfc(e, f); u = max(abs(lf[4]), abs(lf[10])) / (PHI * s_['Zx'] * FY)
                if b_sfrs(e):
                    if not comp: ugb[(d, grp(k))] = max(ugb[(d, grp(k))], u)
                elif name != 'seismic':
                    kk = ('compat' if comp else 'other', d, grp(k)); ugb_c[kk] = max(ugb_c.get(kk, 0), u)
            for e in cols:
                i, j, k = e['grid']; gk = (i, j, grp(k))
                if comp and name not in compat_dirs(e): continue
                if name == 'seismic' and c3stack(e): continue          # C3 stack carries no SFRS load
                lf = lfc(e, f); u = col_util_cls(e, lf)
                if comp:
                    ucomp[gk] = max(ucomp.get(gk, 0), u)
                    if e['kind'] == 'spec' and u >= c3.get('compat', {}).get('u', -1):
                        c3['compat'] = dict(u=round(u, 3), case=f"{name}", P=round(lf[0] / 1e3), Mx=round(max(abs(lf[4]), abs(lf[10])) / 1e6, 1),
                                            My=round(max(abs(lf[5]), abs(lf[11])) / 1e6, 1))
                else:
                    ucol[gk] = max(ucol.get(gk, 0), u)
                    if e['kind'] == 'spec' and u >= c3.get(name, {}).get('u', -1):
                        c3[name] = dict(u=round(u, 3), P=round(lf[0] / 1e3), Mx=round(max(abs(lf[4]), abs(lf[10])) / 1e6, 1),
                                        My=round(max(abs(lf[5]), abs(lf[11])) / 1e6, 1))
                if name == 'seismic':
                    Pmax[e['grid']] = max(Pmax.get(e['grid'], 0), lf[0])
        # strong column / weak beam at the SFRS joints below the roof
        colg = {e['grid']: e for e in cols}
        scwb = {}; worst = {}
        for (i, j, k), e in colg.items():
            if k >= N or (i, j) == (ic, jc): continue
            up = colg[(i, j, k + 1)]; node = e['n2']
            for d, Zc in (('x', 'Zx'), ('y', 'Zy')):
                if (d == 'x' and j == jc) or (d == 'y' and i == ic): continue
                Mpc = 0.0
                for c_ in (e, up):
                    s_ = SEC[c_['sec']]; Cy = PHI * s_['A'] * FY; Cf_ = max(0.0, Pmax.get(c_['grid'], 0))
                    Mpc += min(1.18 * PHI * s_[Zc] * FY * (1 - Cf_ / Cy), PHI * s_[Zc] * FY)
                Mpb = sum(1.1 * RY * SEC[SEC[gb['sec']].get('bare', gb['sec'])]['Zx'] * FY for gb in gird if node in gb['ends'] and bdir(gb) == d)
                r = Mpc / Mpb; scwb[(i, j, k, d)] = r
                for gk in ((i, j, grp(k)), (i, j, grp(k + 1))):
                    worst[gk] = min(worst.get(gk, 9), r)
        # section classes of the SFRS columns (Class 1, or Class 2 where SCWB applies; the top-storey group Class 1)
        cls = {}
        for (i, j, k), e in colg.items():
            if (i, j) == (ic, jc): continue
            gk = (i, j, grp(k)); c_, bt, _ = sec_class(e['sec'], Pmax.get((i, j, k), 0))
            need = 1 if k == N else 2
            cls[gk] = max(cls.get(gk, 0), c_ - need + 1)          # > 1: not allowed
        # panel zones, SFRS X joints (strong axis)
        pz = {}
        for (i, j, k), e in colg.items():
            if k >= N or j == jc or (i, j) == (ic, jc): continue
            gs = SEC[MFSEC[key][grp(k)]]; cs = SEC[e['sec']]
            nb = sum(1 for gb in gird if e['n2'] in gb['ends'] and bdir(gb) == 'x')
            Vf = nb * 1.1 * RY * gs['Zx'] * FY / gs['d']; Vr = 0.55 * PHI * FY * cs['d'] * cs['w']
            pz[(i, j, k)] = (Vf / Vr, max(0.0, Vf / (0.55 * PHI * FY * cs['d']) - cs['w']))
        info = dict(it=it, T={d: round(v, 3) for d, v in Tf.items()}, Ts={d: round(v, 3) for d, v in Ts.items()},
                    drift={d: round(v, 4) for d, v in drift.items()}, ugb={f'{d}{g}': round(v, 2) for (d, g), v in ugb.items()},
                    ucol=round(max(v for gk, v in ucol.items() if gk[:2] != (ic, jc)), 3),
                    scwb={d: round(min(v for k_, v in scwb.items() if k_[3] == d), 3) for d in 'xy'},
                    c3=c3.get('compat'), mfx=dict(MFSEC[key]), mfy=dict(MFSEC_Y[key]))
        log.append(info)
        if verbose: print(key, info, flush=True)
        # ---- resize ----
        changed = False
        ysf = [gk for gk in set((i, j, grp(k)) for (i, j, k) in colg) if gk[:2] != (ic, jc) and gk[0] != ic]
        def up_col(gk):
            cur = colsec(*gk)
            nxt = MFC[0] if cur not in MFC else (MFC[MFC.index(cur) + 1] if cur != MFC[-1] else None)
            if nxt: COLSEC[key][gk] = nxt
            return bool(nxt)
        def up_beam(tab, g):
            if tab[g] != MFG[-1]:
                tab[g] = MFG[MFG.index(tab[g]) + 1]; return True
            return False
        if drift['y'] > 0.025:       # weak-axis frames: column stiffness governs
            ch = [up_col(gk) for gk in ysf]
            changed = any(ch)
            if not changed:
                changed = any([up_beam(MFSEC_Y[key], g) for g in range(3)])
        if drift['x'] > 0.025:
            changed = any([up_beam(MFSEC[key], g) for g in range(3)]) or changed
        for (d, g), v in ugb.items():
            if v > 1.0:
                changed = up_beam(MFSEC[key] if d == 'x' else MFSEC_Y[key], g) or changed
        if not changed:
            for gk in set(list(worst) + list(ucol) + list(cls)):
                if gk[:2] == (ic, jc):
                    if gk[2] > 0 and (ucol.get(gk, 0) > 1.0 or ucomp.get(gk, 0) > 1.0):   # C3 above storey 1: strength only
                        changed = up_col(gk) or changed
                    continue
                if worst.get(gk, 9) < 1.0 or ucol.get(gk, 0) > 1.0 or ucomp.get(gk, 0) > 1.0 or cls.get(gk, 0) > 1:
                    changed = up_col(gk) or changed
        if not changed:
            break
    ok = dict(drift=max(drift.values()) <= 0.025, beams=max(ugb.values()) <= 1.0,
              cols=max(v for gk, v in ucol.items() if gk[:2] != (ic, jc)) <= 1.0,
              scwb=min(scwb.values()) >= 1.0, cls=max(cls.values()) <= 1, compat=max(ucomp.values()) <= 1.0)
    c3cls = sec_class('W310x97')
    S = dict(key=key, site=site, layout=None, system='Type LD MRF (CSA S16-24 27.4), C3 gridlines not part of the SFRS', hazard=sp,
             T=Tf, T_sfrs=Ts, wind=winfo, U2_wind=U2w,
             wind_drift=dict(max=round(dW, 6), ratio=round(1 / max(dW, 1e-9)), limit='h/500', ok=dW <= 1 / 500),
             seismic=einfo, U2_seismic=U2e, seismic_drift={d: dict(ratio=round(v, 5), limit=0.025, ok=v <= 0.025) for d, v in drift.items()},
             girders={str(g): dict(sec=MFSEC[key][g], u=round(ugb[('x', g)], 3)) for g in range(3)},
             beams_y={str(g): dict(sec=MFSEC_Y[key][g], u=round(ugb[('y', g)], 3)) for g in range(3)},
             col_max=round(max(v for gk, v in ucol.items() if gk[:2] != (ic, jc)), 3),
             c3_envelope=round(max(v for gk, v in ucol.items() if gk == (ic, jc, 0)), 3),
             scwb=dict(min=round(min(scwb.values()), 3), min_x=round(min(v for k_, v in scwb.items() if k_[3] == 'x'), 3),
                       min_y=round(min(v for k_, v in scwb.items() if k_[3] == 'y'), 3), c3_joint=None,
                       note='SFRS joints only, both directions (27.4.2.2); the C3 joints are not SFRS joints'),
             panel_zone=dict(max=round(max(v[0] for v in pz.values()), 3), c3=None,
                             doubler_mm=round(max(v[1] for v in pz.values()), 1),
                             note='SFRS X joints: 1.1 Ry Mp / db against 0.55 phi Fy dc w; > 1 needs doubler plates (thickness shown, total)'),
             sections_class={n: dict(cls=sec_class(n)[0], bt=round(sec_class(n)[1], 2)) for n in
                             sorted(set([colsec(*gk) for gk in set((i, j, grp(k)) for (i, j, k) in colg)] + list(MFSEC[key].values()) + list(MFSEC_Y[key].values())), key=lambda n: SEC[n]['A'])},
             c3=dict(sec='W310x97', cls=c3cls[0], bt=round(c3cls[1], 2), lim2=round(170 / math.sqrt(FY), 2), lim3=round(200 / math.sqrt(FY), 2),
                     sfrs=False, checks=c3,
                     note='Class 3 (flange): not permitted as a Type LD MRF column (S16-24 27.4.2.1). Gridlines through C3 taken out of the SFRS; '
                          'C3 checked for gravity, wind and for the forces at the design drift RdRo x elastic drift (27.1.4), Class 3 resistances (elastic S).'),
             compat=dict(factor={d: round(v, 3) for d, v in cfac.items()}, drift_ratio={d: round(v, 3) for d, v in rcomp.items()},
                         max_col=round(max(ucomp.values()), 3), c3=c3.get('compat'),
                         beams={f'{kk[0]}_{kk[1]}{kk[2]}': round(v, 3) for kk, v in ugb_c.items()},
                         note='full model (moment connections on the C3 gridlines) under E, scaled to RdRo x the SFRS-model drift; '
                              'gravity 1.0D+0.5L+0.25S'),
             ok=ok, col_upsized={f'{i},{j},{g}': v for (i, j, g), v in COLSEC[key].items()}, braces={}, iterations=it + 1, log=log)
    return S


def wind_only(key):
    """S2, T01, T2 (Winnipeg): NBC 2020 wind both directions + notional loads (no bracing redesign; U2 not applied)"""
    T = modal(key); sp = SITES['Winnipeg']
    Fw, info = wind_loads(key, T, sp['q50']); W, Pf = floor_weights(key)
    tab = {'W': {k: Fw['x'][k] + 0.005 * Pf[k] * 1e3 / 1.4 for k in Fw['x']}, 'Wy': {k: Fw['y'][k] + 0.005 * Pf[k] * 1e3 / 1.4 for k in Fw['y']}}
    sysd = ('CLT shear walls (7-ply, 245 mm), 2 x 18 m + 2 x 16 m on the perimeter' if key == 'T2' and model.BUILD['T2']['N'] > 6
            else 'existing lateral system, wind loads only (checks in the member tables)')
    return tab, dict(key=key, site='Winnipeg', T={d: round(v, 3) for d, v in T.items()}, wind=info, hazard=sp, system=sysd)


def main():
    keys = sys.argv[1:] or list(KEYS_ALL)
    if '--mf' in keys:     # S2 seismic check (Winnipeg) and S2E design (Vancouver)
        summ = json.load(open('out/lateral.json')); latf = json.load(open(model.LAT_FILE))
        d = json.load(open(model.DESIGN_FILE)) if os.path.exists(model.DESIGN_FILE) else {}
        for key in [k for k in ('S2', 'S2E', 'S2E_R') if k in keys] or ('S2', 'S2E', 'S2E_R'):     # python lateral.py --mf [S2] [S2E] [S2E_R]
            LAT.pop(key, None)
            S = design_lmrf(key) if key == 'S2E' else design_mf(key)
            if key == 'S2E':
                d[key] = dict(brsec={}, girder=None, links=None, mf={str(g): v for g, v in MFSEC[key].items()},
                              mfy={str(g): v for g, v in MFSEC_Y[key].items()},
                              cols={f'{i},{j},{g}': v for (i, j, g), v in COLSEC.get(key, {}).items()} or None)
                json.dump(d, open(model.DESIGN_FILE, 'w'), indent=1)
            T = S['T']; sp = SITES[S['site']]; Fw, _ = wind_loads(key, T, sp['q50']); W, Pf = floor_weights(key)
            RdRo = {dd: S['seismic'][dd]['RdRo'] for dd in ('x', 'y')}
            Fe, _ = seismic_loads(key, T, sp['Sa'], RdRo, mf=True); U2e = S['U2_seismic']; U2 = S['U2_wind']
            b = model.BUILD[key]; By, Bx = b['ny'] * b['sy'], b['nx'] * b['sx']
            tab = {'W': {k: (Fw['x'][k] + 0.005 * Pf[k] * 1e3 / 1.4) * U2['x'] for k in Fw['x']},
                   'Wy': {k: (Fw['y'][k] + 0.005 * Pf[k] * 1e3 / 1.4) * U2['y'] for k in Fw['y']},
                   'Ex': {k: f * U2e['x'] for k, f in Fe['x'].items()}, 'Ey': {k: f * U2e['y'] for k, f in Fe['y'].items()},
                   'Tx': {k: 0.1 * By * f * U2e['x'] for k, f in Fe['x'].items()}, 'Ty': {k: 0.1 * Bx * f * U2e['y'] for k, f in Fe['y'].items()}}
            latf[key] = {c: {str(k): v for k, v in dd.items()} for c, dd in tab.items()}; LAT[key] = tab
            S['T'] = {dd: round(v, 3) for dd, v in S['T'].items()}
            S['U2_wind'] = {dd: round(v, 3) for dd, v in S['U2_wind'].items()}; S['U2_seismic'] = {dd: round(v, 3) for dd, v in U2e.items()}
            summ[key] = S
            json.dump(summ, open('out/lateral.json', 'w'), indent=1, default=str); json.dump(latf, open(model.LAT_FILE, 'w'))
            print(json.dumps(S, default=str)[:2500], flush=True)
        return
    if '--t2-walls' in keys:   # 11-storey T2 CLT shear-wall check from out/ambient_T2.json (run ambient.py T2 first)
        summ = json.load(open('out/lateral.json')); o = json.load(open('out/ambient_T2.json')); cb = o['combos']; b = model.BUILD['T2']
        Lx, Ly = (b['nx'] - 2) * b['sx'], (b['ny'] - 2) * b['sy']   # wall lengths (mm), two walls per direction
        V = {d: 1.4 * summ['T2']['wind'][d]['V'] for d in ('x', 'y')}
        wv = [e for e in o['elems'] if e['k'] == 'wallv']; jl = [cb.index(c) for c in cb if c[:2] in ('C4', 'C5')]
        Nmin = min(e['r'][j][1] for e in wv for j in jl); Nmax = max(e['r'][j][1] for e in wv for j in jl)
        strip = model.SEC['CLTW_V']['A']
        summ['T2']['walls'] = dict(
            layout='7-ply CLT 245 mm shear walls on all four sides: 2 x 18 m along X (y = 0, 24 m), 2 x 16 m along Y (x = 0, 24 m), corners open',
            Vf_kN={d: round(v) for d, v in V.items()}, v_kN_per_m=dict(x=round(V['x'] / (2 * Lx / 1e3), 1), y=round(V['y'] / (2 * Ly / 1e3), 1)),
            chord_comp_kN=round(-Nmin), chord_tens_kN=round(max(0.0, Nmax)), comp_stress_MPa=round(-Nmin * 1e3 / strip, 1),
            drift=f"1/{round(1 / o['drift'])} (SLS wind, limit 1/500)",
            note='Factored wind 1.4W incl. notional loads. Chord forces per 3 m vertical wall strip (3 longitudinal layers, 105 mm). '
                 'Panel shear stiffness incl. connections modelled with equivalent diagonals (assumed); C3 load and K_NS do not depend on it. '
                 'Shear connections (brackets/screws) and hold-downs for the tension chord not designed.')
        print(summ['T2']['walls']); json.dump(summ, open('out/lateral.json', 'w'), indent=1, default=str)
        return
    if '--wind-only' in keys:
        summ = json.load(open('out/lateral.json')); latf = json.load(open(model.LAT_FILE))
        for key in ('S2', 'T01', 'T2'):
            tab, S = wind_only(key); summ[key] = S
            latf[key] = {c: {str(k): v for k, v in d.items()} for c, d in tab.items()}
            print(key, S['T'], S['wind'], flush=True)
        json.dump(summ, open('out/lateral.json', 'w'), indent=1, default=str); json.dump(latf, open(model.LAT_FILE, 'w'))
        return
    summ = json.load(open('out/lateral.json')) if os.path.exists('out/lateral.json') else {}
    latf = json.load(open(model.LAT_FILE)) if os.path.exists(model.LAT_FILE) else {}
    for key in keys:
        LAT.pop(key, None)
        S = design(key)
        save([key])
        tab = lat_tables(key, S)
        latf[key] = {c: {str(k): v for k, v in d.items()} for c, d in tab.items()}
        LAT[key] = tab
        S['T'] = {d: round(v, 3) for d, v in S['T'].items()}
        S['U2_wind'] = {d: round(v, 3) for d, v in S['U2_wind'].items()}
        if 'U2_seismic' in S: S['U2_seismic'] = {d: round(v, 3) for d, v in S['U2_seismic'].items()}
        S['iterations'] = len(S['iterations'])
        summ[key] = S
        json.dump(summ, open('out/lateral.json', 'w'), indent=1, default=str)
        json.dump(latf, open(model.LAT_FILE, 'w'))
        print(json.dumps({k: v for k, v in S.items() if k not in ('hazard',)}, default=str)[:3000], flush=True)


if __name__ == '__main__':
    main()
