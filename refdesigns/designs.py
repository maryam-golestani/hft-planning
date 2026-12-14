"""Code design of the HFT reference buildings: NBC 2020 Part 4 loads, CSA S16-24 members, Clause 27 seismic.

Every design keeps C3 (ground storey, middle column) as the W310x97 specimen.

Buildings (defined in model.py, 6 and 12 storeys, 4 x 4 bays of 6 m, 3.81 m storeys):
  MF{N}_WPG, MF{N}_MTL  moment frame (repo S2 layout: every beam end moment-connected, all column strong axes
                        along X, Y beams to column webs), Type MD MRF (Rd 3.5, Ro 1.5); RBS beams in Montreal
  W1_{N}  Winnipeg, X braces in the end bays of both C3 gridlines, tension-only (LD CBF, Rd 2.0, Ro 1.3)
  W2_{N}  Winnipeg, one diagonal per bay from the outer column base to C3's top, tension-only
  E1_{N}  Vancouver, same geometry as W2, tension-compression Type LD CBF (Rd 2.0, Ro 1.3)
  E2_{N}  Vancouver, Type D EBF (Rd 4.0, Ro 1.5), links (e = 1.0 m) between C3 and the brace points
Winnipeg is SC0 (S16 27.1.1: Clause 27 not applied); Montreal (X300) and Vancouver are SC4.

What is checked
  NBC 4.1.3.2 combinations 1-5 (wind and earthquake in +-X and +-Y), notional loads 0.005 x gravity (S16 8.4.3.3),
  P-delta by U2 (8.4.3.2; 27.1.8 for seismic with Clause 27, U2 <= 1.4), NBC 4.1.8.11 ESFP with computed periods
  (capped 1.5Ta MRF / 2.0Ta braced), Vmin/Vmax, Ft, accidental torsion +-0.10Dn, drift 0.025hs x RdRo/IE,
  torsional sensitivity B, wind drift h/500 (SLS, Iw 0.75).
  Members: S16 13.3, 13.5, 13.6, 13.8/13.9 with section class (Class 3 uses 13.8.4); shear 13.4.
  Tension-only braces: compression braces removed per load direction; slack under gravity; L/r <= 300.
  CBF (Clause 27.6 -> 27.5): brace KL/r and b/t, probable brace forces, braced-bay columns for probable forces
  capped at RdRo = 1.0 plus 0.2ZFy single curvature, gravity columns Class 3 + drift compatibility (27.1.4).
  EBF (27.7, simplified): link shear and rotation, probable link shear 1.3 Ry Vp, braces / beams outside the
  link / columns for the link overstrength (capped at RdRo = 1.0 / 1.3), link end moments into C3.
  MRF (27.3 -> 27.2): beams Class 1/2, Mb,prob = 1.1 RyFy Z, column stability (both axes, NBC 4.1.8.15(7)),
  strong column / weak beam, panel zones (doublers reported), base-hinge axial limits.
Not covered: connections (link-to-column needs tests, 27.7.9; web moment connections), splices, diaphragms,
foundations, partial wind cases, vibration, dynamic analysis where NBC 4.1.8.7 requires it.

    python designs.py [key ...]   -> out/design_<key>.json; python designs.py --report -> out/designs.md
"""
import json, math, os, sys, copy
import openseespy.opensees as ops
import model, s16
from model import build, solve, SEC, H

FY, PHI = 350.0, 0.9
RYFY_W, RYFY_HSS = 385.0, 460.0
G_ACC = 9810.0                       # mm/s2

SITES = {
    # Winnipeg: NBC 2020 Table C-3 Sa(0.2) = 0.054; other periods scaled from an eastern spectral shape (SC0 either way)
    'WPG': dict(name='Winnipeg', SA={0.2: 0.054, 0.5: 0.032, 1.0: 0.017, 2.0: 0.0078, 5.0: 0.0021, 10.0: 0.0007},
                S=0.8 * 1.9 + 0.2, q50=0.45, sc='SC0', clause27=False),
    # Montreal 45.542,-73.655, site X300, NBC 2020 hazard tool (2%/50 yr); climate NBC Table C-2 (Ss 2.6, Sr 0.4, q50 0.44)
    'MTL': dict(name='Montreal', SA={0.2: 0.751, 0.5: 0.543, 1.0: 0.293, 2.0: 0.133, 5.0: 0.0345, 10.0: 0.0109},
                S=0.8 * 2.6 + 0.4, q50=0.44, sc='SC4', clause27=True),
    # Vancouver City Hall: Sa(0.2) = 0.848 matches NBC 2020 Table C-3 (X450); the other periods are the NBC 2015
    # Site Class C values (same placeholder as braced_c3.py) until the NBC 2020 hazard-tool values are entered.
    # Climate NBC 2020 Table C-2 (Vancouver, 40 m): Ss 1.8, Sr 0.2, q50 0.45.
    'VAN': dict(name='Vancouver', SA={0.2: 0.848, 0.5: 0.751, 1.0: 0.425, 2.0: 0.257, 5.0: 0.080, 10.0: 0.029},
                S=0.8 * 1.8 + 0.2, q50=0.45, sc='SC4', clause27=True),
    # Vancouver, Masoud's hazard set (his lateral.py, S2E): Adams et al. (2019) 12CCEE Table 2, site class C,
    # 6th-generation values prepared for NBC 2020 (to be confirmed with the NRCan NBC 2020 hazard tool for the site)
    'VAN20': dict(name='Vancouver', SA={0.2: 1.10, 0.5: 0.82, 1.0: 0.47, 2.0: 0.28, 5.0: 0.075, 10.0: 0.032},
                  S=0.8 * 1.8 + 0.2, q50=0.45, sc='SC4', clause27=True),
}
SYS = {'MF': dict(name='Type MD MRF', Rd=3.5, Ro=1.5, kind='mrf', Tcoef=0.085, cap=1.5),
       # Type LD MRF (S16 27.4): 30 m limit in SC4; strong-column per 27.2.3.3 with Rsh = 1.0 (27.4.2.2);
       # panel zone per 27.2.4.2 (27.4.3); columns Class 1, or Class 2 with the strong-column check
       'MFLD': dict(name='Type LD MRF', Rd=2.0, Ro=1.3, kind='mrf', Tcoef=0.085, cap=1.5, ld=True),
       'W': dict(name='Type LD CBF, tension-only', Rd=2.0, Ro=1.3, kind='cbf', Tcoef=0.025, cap=2.0, tonly=True),
       'E1': dict(name='Type LD CBF', Rd=2.0, Ro=1.3, kind='cbf', Tcoef=0.025, cap=2.0),
       'E2': dict(name='Type D EBF', Rd=4.0, Ro=1.5, kind='ebf', Tcoef=0.025, cap=2.0),
       # Masoud's layouts (model.MASOUD): wind-designed tension-compression braces in Winnipeg, and his E2, where the
       # gridline-C EBF acts with the perimeter LD CBF braces in X, so NBC 4.1.8.9(4) limits RdRo to the CBF value
       'CBF': dict(name='Type LD CBF', Rd=2.0, Ro=1.3, kind='cbf', Tcoef=0.025, cap=2.0),
       'ME2': dict(name='Type D EBF (gridline C) + Type LD CBF (perimeter), RdRo of the CBF (NBC 4.1.8.9(4))',
                   Rd=2.0, Ro=1.3, kind='ebf', Tcoef=0.025, cap=2.0)}


def fam(v):
    f = model.BUILD.get(v, {}).get('fam')
    if f: return f
    return 'MF' if v.startswith('MF') else 'W' if v.startswith('W') else v[:2]


VARIANTS = {k: ('S2' if fam(k) in ('MF', 'MFLD') else 'S01', b['site']) for k, b in model.BUILD.items() if b.get('site')}
SYSTEMS = {}


def sysof(v):
    return SYS[fam(v)]


NSTOREY = {}
OCC = {'MFU_S': dict(llr='3'), 'MFU_XS': dict(llr='3'), 'MFU_XH': dict(llr='3')}
GRAV_C3 = set()
C3SEC = {'MFV_107': 'W310x107', 'MW1_107': 'W310x107', 'MW3_107': 'W310x107', 'MV3_107': 'W310x107'}      # per-variant design section for C3 (default W310x97); the test still uses the W310x97 specimen
ORIENT_S2 = 'repo'
IE = 1.0
# Reduced beam section (RBS, CISC "Moment Connections for Seismic Applications") for the Montreal moment-frame beams:
# flange cut c = 0.25 bf, a = 0.625 bf, b = 0.75 d -> Z_RBS = Zx - 2 c tf (d - tf), hinge at x = a + b/2 from the column face.
RBS = {k: True for k in VARIANTS if k.startswith('MF') and k.endswith('MTL')}
RBS['M_S2E'] = True
RBS['MFV_MD'] = RBS['MFV_LD'] = RBS['MFV_107'] = RBS['MV3_107'] = True
# Minimum girder size, chosen to raise the restraint at C3 (K_NS) above the code minimum: MF6_WPG_K is MF6_WPG with
# W530x101 girders and Y beams on every floor (K_NS/K_PS about 0.2 instead of 0.1); sizing may still increase them.
BEAMMIN = {'MF6_WPG_K': 'W530x101'}   # 6-storey Vancouver moment frames on Masoud's hazard set          # Masoud's S2 moved to Vancouver: same treatment as the Montreal moment frames


def rbs(s):
    c = 0.25 * s['b']
    return dict(Z=s['Zx'] - 2 * c * s['t'] * (s['d'] - s['t']), x=0.625 * s['b'] + 0.375 * s['d'])

W_ALL = sorted([n for n in SEC if n.startswith('W') and 'd' in SEC[n] and 'Cw' in SEC[n]], key=lambda n: SEC[n]['A'])
COLS = [n for n in W_ALL if n.startswith('W310x') and SEC[n]['A'] >= 12000]               # W310x97 and heavier
# 2026-12-14: tall Vancouver braced frames need more than W310x500 at the base of the perimeter braced bays (27.5.5.2
# capacity forces, already capped at RdRo = 1.0 per 27.1.2.2(b)), so W360 jumbo shapes heavier than W310x500 follow
COLS += sorted([n for n in W_ALL if n.startswith('W360x') and SEC[n]['A'] > SEC['W310x500']['A']], key=lambda n: SEC[n]['A'])
BEAMS = [n for n in W_ALL if n.split('x')[0] in ('W360', 'W410', 'W460', 'W530', 'W610', 'W690', 'W760', 'W840', 'W920')
         and s16.w_class(SEC[n]) <= 2]
BEAMS.sort(key=lambda n: SEC[n]['Ix'])
BEAMS_Z = sorted(BEAMS, key=lambda n: SEC[n]['Zx'])            # strength-governed beams (links, collectors)
INF_LIST = sorted([n for n in W_ALL if n.split('x')[0] in ('W310', 'W360', 'W410', 'W460') and s16.w_class(SEC[n]) <= 2]
                  + ['W310x33'], key=lambda n: SEC[n]['Zx'])
LINKS = sorted([n for n in W_ALL if n.split('x')[0] in ('W250', 'W310', 'W360', 'W410', 'W460', 'W530')
                and s16.w_class(SEC[n]) <= 1], key=lambda n: SEC[n]['A'])    # EBF link / beam candidates (Class 1)
HSSB = sorted([n for n in SEC if n.startswith('HS') and 'bt' in SEC[n] and SEC[n]['b'] >= 89], key=lambda n: SEC[n]['A'])


def S_of_T(SA, T):
    pts = sorted(SA)
    if T <= 0.2: return max(SA[0.2], SA[0.5])
    if T >= pts[-1]: return SA[pts[-1]]
    for a, b in zip(pts, pts[1:]):
        if a <= T <= b:
            ya = max(SA[0.2], SA[0.5]) if a == 0.2 else SA[a]
            return ya + (SA[b] - ya) * (T - a) / (b - a)


# ======================================================================================
# registration of a design in model.py dictionaries
# ======================================================================================
def register(v, sec):
    base, site = VARIANTS[v]
    model.LOADS[v] = dict(model.LOADS.get(v) or model.LOADS[model.BUILD[v]['ref']], S=round(SITES[site]['S'], 3))
    model.SITE[v] = dict(name=SITES[site]['name'], q50=SITES[site]['q50'])
    model.COLSEC[v] = dict(sec['col'])
    model.INFILL[v] = sec.get('infill', 'W310x33')
    if sec.get('gird'): model.GIRDSEC[v] = sec['gird']
    if base == 'S2':
        model.BEAMSEC[v] = {(d, k): s for (d, k), s in sec['beam'].items()}
    else:
        model.BRSEC[v] = {tuple(k): s for k, s in sec['brace'].items()}
        model.BRBEAM[v] = {tuple(k): s for k, s in sec['chev'].items()}
    model.BRSKIP[v] = set(sec.get('skip', ()))
    model.MFBEAMSEC[v] = {k2: s2 for k2, s2 in sec.get('mfbeam', {}).items()}


# ======================================================================================
# analysis: unit cases by superposition
# ======================================================================================
def storey_weights(v):
    b = model.BUILD[v]; ld = model.LOADS[v]; N = b['N']
    A = model.plan_dims(b)[0] * model.plan_dims(b)[1] / 1e6       # m2
    ncol = (b['nx'] + 1) * (b['ny'] + 1)
    colw = ncol * H * 1.0 / 1e3                                    # kN per storey (model self-weight 1 N/mm)
    W = {}
    for k in range(1, N + 1):
        roof = k == N
        W[k] = dict(D=A * (ld['Droof'] if roof else ld['D']) + colw, L=0.0 if roof else A * ld['L'], S=A * ld['S'] if roof else 0.0)
    return W                                                       # kN


def extract(R):
    """member forces of the current solved model: dict tag -> values"""
    out = {}
    for e in R.elems:
        t = e['tag']
        if e['kind'] in ('brace', 'wall'):
            out[t] = (ops.basicForce(t)[0],); continue
        lf = ops.eleResponse(t, 'localForce')
        if e['kind'] in ('col', 'spec'):
            # N (tension +), strong-axis moments i,j, weak-axis moments i,j
            out[t] = (-lf[0], lf[4], lf[10], lf[5], lf[11])
        else:
            out[t] = (-lf[0], lf[4], -lf[10], lf[2], lf[8])            # N, Mi, Mj (sagging +), Vi, Vj
    return out


def node_disp(R):
    return {k: ops.nodeDisp(m)[:6] for k, m in R.masters.items()}


def corner_disp(R):
    b = R.b; hx = 2
    cs = [(0, 0), (b['nx'] * hx, 0), (0, b['ny']), (b['nx'] * hx, b['ny'])]
    return {k: [ops.nodeDisp(R.grid[(i, j, k)])[:2] for (i, j) in cs] for k in range(0, R.N + 1)}


def periods(v, W):
    R = build(v, cases=None)
    b = R.b; Lx, Ly = model.plan_dims(b)
    for k, m in R.masters.items():
        ms = (W[k]['D'] + 0.25 * W[k]['S']) * 1e3 / G_ACC
        ops.mass(m, ms, ms, 0, 0, 0, ms * (Lx ** 2 + Ly ** 2) / 12)
    ops.wipeAnalysis(); ops.constraints('Transformation'); ops.numberer('RCM'); ops.system('UmfPack')
    lam = ops.eigen(6)
    top = R.masters[R.N]; T = {}
    for i, l in enumerate(lam):
        ux, uy, rz = ops.nodeEigenvector(top, i + 1, 1), ops.nodeEigenvector(top, i + 1, 2), ops.nodeEigenvector(top, i + 1, 6)
        rz *= max(Lx, Ly) / 2
        d = 'X' if abs(ux) >= max(abs(uy), abs(rz)) else 'Y' if abs(uy) >= abs(rz) else 'R'
        T.setdefault(d, 2 * math.pi / math.sqrt(l))
    ops.wipeAnalysis()
    return T


def esfp(v, W, T):
    base, site = VARIANTS[v]; sy = sysof(v); SA = SITES[site]['SA']
    N = model.BUILD[v]['N']; hn = N * H / 1000
    Wt = sum(W[k]['D'] + 0.25 * W[k]['S'] for k in W)
    RdRo = sy['Rd'] * sy['Ro']
    Temp = sy['Tcoef'] * (hn ** 0.75 if sy['kind'] == 'mrf' else hn)
    out = {}
    for d in ('X', 'Y'):
        Ta = min(T.get(d, Temp), sy['cap'] * Temp)
        V = S_of_T(SA, Ta) * IE * Wt / RdRo
        Vmin = S_of_T(SA, 2.0) * IE * Wt / RdRo
        Vmax = max(2 / 3 * S_of_T(SA, 0.2), S_of_T(SA, 0.5)) * IE * Wt / RdRo
        Vd = min(max(V, Vmin), Vmax)
        Ft = 0 if Ta <= 0.7 else min(0.07 * Ta * Vd, 0.25 * Vd)
        wh = {k: (W[k]['D'] + 0.25 * W[k]['S']) * k for k in W}; swh = sum(wh.values())
        F = {k: (Vd - Ft) * wh[k] / swh for k in W}; F[N] += Ft
        out[d] = dict(Tcomp=round(T.get(d, 0), 3), Temp=round(Temp, 3), Ta=round(Ta, 3), S=round(S_of_T(SA, Ta), 4),
                      V=round(V), Vmin=round(Vmin), Vmax=round(Vmax), Vd=round(Vd), Ft=round(Ft), F=F, W=round(Wt))
    out['RdRo'] = RdRo
    out['SC'] = SITES[site]['sc']
    return out


def dyn_wind(v, T):
    """NBC 2020 4.1.7.2 dynamic-sensitivity classification and 4.1.7.8 Dynamic Procedure gust factor, open terrain
    (NBC Structural Commentaries along-wind formulation: K = 0.08, Ce = (z/10)^0.28, V = 39.2 sqrt(q) at 10 m,
    mean-speed exponent 0.14, damping 1% for the bare steel frame). Verify the constants against the Commentaries."""
    import numpy as np
    b = model.BUILD[v]; N = b['N']; Ht = N * H / 1000.0
    q = model.SITE.get(v, {}).get('q50', 0.45)
    K = 0.08; V = 39.2 * math.sqrt(q); VH = V * (Ht / 10.0) ** 0.14
    CeH = max(1.0, (Ht / 10.0) ** 0.28); beta = 0.010
    out = {}
    for d in ('X', 'Y'):
        f0 = 1.0 / T[d]
        w = (model.plan_dims(b)[1] if d == 'X' else model.plan_dims(b)[0]) / 1000.0   # face width normal to the wind
        x = np.linspace(1e-4, 914.0 / Ht, 4000)
        B = 4.0 / 3.0 * float(np.trapezoid(1.0 / (1 + x * Ht / 457.0) / (1 + x * w / 122.0) * x / (1 + x * x) ** (4.0 / 3.0), x))
        sz = math.pi / 3.0 / (1 + 8 * f0 * Ht / (3 * VH)) / (1 + 10 * f0 * w / VH)
        x0 = 1220.0 * f0 / VH; Fg = x0 * x0 / (1 + x0 * x0) ** (4.0 / 3.0)
        sig = math.sqrt(K / CeH * (B + sz * Fg / beta))
        nu = f0 * math.sqrt(sz * Fg / (sz * Fg + beta * B))
        gp = math.sqrt(2 * math.log(3600 * nu)) + 0.577 / math.sqrt(2 * math.log(3600 * nu))
        out[d] = dict(f0=round(f0, 3), B=round(B, 3), s=round(sz, 4), F=round(Fg, 4), gp=round(gp, 2),
                      Cg=round(1 + gp * sig, 2), K=K, CeH=round(CeH, 3), beta=beta, VH=round(VH, 1))
    flow = min(out['X']['f0'], out['Y']['f0'])
    wmin = min(model.plan_dims(b)) / 1000.0
    out['sensitive'] = bool(0.25 <= flow < 1.0 or Ht > 60.0 or Ht > 4.0 * wmin)
    out['very_sensitive'] = bool(flow <= 0.25 or Ht > 6.0 * wmin)
    return out


def wind_dyn_forces(v, Cg, d):
    """storey wind forces (N) by the Dynamic Procedure: q50 x Ce_dyn(z) x Cg(computed) x Cp 1.3"""
    b = model.BUILD[v]; q = model.SITE.get(v, {}).get('q50', 0.45) * 1e-3
    Bw = model.plan_dims(b)[1] if d == 'X' else model.plan_dims(b)[0]
    out = {}
    for k in range(1, b['N'] + 1):
        z = k * H / 1000.0
        out[k] = q * max(0.9, (z / 10.0) ** 0.28) * Cg * 1.3 * Bw * H * (0.5 if k == b['N'] else 1.0)
    return out


def run_units(v, W, E, WF=None):
    """solve every unit case; returns forces[case][tag], disp[case][k], corners[case][k], R (last), wind forces.
    Tension-only bracing (model.TONLY): gravity cases without braces (slack), lateral cases solved per sign with
    the braces in compression removed (iterated), stored as 'EX+' / 'EX-' etc. = response to the load in that sign."""
    b = model.BUILD[v]; N = b['N']; Lx, Ly = model.plan_dims(b); Dn = {'X': Ly, 'Y': Lx}
    F, D, C = {}, {}, {}
    tonly = v in model.TONLY
    def lat(name, loads):
        R = build(v, cases={})
        for k, vec in loads.items():
            ops.load(R.masters[k], *vec)
        solve(); F[name] = extract(R); D[name] = node_disp(R); C[name] = corner_disp(R); return R
    model.BRSKIP[v] = set()
    R0 = build(v, cases={}); allb = {e['bid']: e['tag'] for e in R0.elems if e['kind'] == 'brace' and model.ton_line(v, e['line'])}
    if tonly: model.BRSKIP[v] = set(allb)
    for c in ('D', 'L', 'S'):
        R = build(v, cases={c: 1.0}); solve(); F[c] = extract(R); D[c] = node_disp(R); C[c] = corner_disp(R)
    wf0 = model.wind_forces(R0)
    wfs = {d: (WF or {}).get(d) or wf0 for d in ('X', 'Y')}
    for d, ix in (('X', 0), ('Y', 1)):
        wf = wfs[d]
        vec = lambda f, ix=ix: [f if i == ix else 0.0 for i in range(6)]
        for sg in ((1, -1) if tonly else (1,)):
            sfx = ('+' if sg > 0 else '-') if tonly else ''
            if tonly:     # remove braces in compression under this load direction
                skip = set()
                for _ in range(4):
                    model.BRSKIP[v] = skip
                    lat('_', {k: vec(sg * E[d]['F'][k] * 1e3) for k in E[d]['F']})
                    new = {bid for bid in allb if bid in skip or (allb[bid] in F['_'] and F['_'][allb[bid]][0] < 0)}
                    if new == skip: break
                    skip = new
                del F['_'], D['_'], C['_']
                TSKIP.setdefault(v, {})[d + sfx] = sorted(skip)
            lat('W' + d + sfx, {k: vec(sg * wf[k]) for k in wf})
            lat('E' + d + sfx, {k: vec(sg * E[d]['F'][k] * 1e3) for k in E[d]['F']})
            lat('T' + d + sfx, {k: [0, 0, 0, 0, 0, sg * E[d]['F'][k] * 1e3 * 0.10 * Dn[d]] for k in E[d]['F']})
            for c in ('D', 'L', 'S'):
                R = lat('N' + d + c + sfx, {k: vec(sg * 0.005 * W[k][c] * 1e3) for k in W})
    model.BRSKIP[v] = set()
    return F, D, C, R, wfs


TSKIP = {}


# ======================================================================================
# combinations
# ======================================================================================
def combos(seis, tonly=False):
    """list of dict(name, g={D,L,S}, lat={case: f}, kind, dir, sign). tonly: lateral cases are sign-specific
    ('EX+' = response to +X load with the compression braces removed), so their factors are not negated."""
    out = []
    grav = [('C1 1.4D', dict(D=1.4)), ('C2 1.25D+1.5L+1.0S', dict(D=1.25, L=1.5, S=1.0)),
            ('C3 1.25D+1.5S+1.0L', dict(D=1.25, L=1.0, S=1.5))]
    wind = [('C2w 1.25D+1.5L+0.4W', dict(D=1.25, L=1.5), 0.4), ('C3w 1.25D+1.5S+0.4W', dict(D=1.25, S=1.5), 0.4),
            ('C4 1.25D+1.4W+0.5L', dict(D=1.25, L=0.5), 1.4), ('C4s 1.25D+1.4W+0.5S', dict(D=1.25, S=0.5), 1.4),
            ('C5 0.9D+1.4W', dict(D=0.9), 1.4)]
    for d in ('X', 'Y'):
        for sg in (1, -1):
            sx_ = ('+' if sg > 0 else '-') if tonly else ''
            s1 = 1 if tonly else sg
            nl = lambda g: {'N' + d + c + sx_: s1 * f for c, f in g.items()}
            for n, g in grav:
                out.append(dict(name=n, g=g, lat=nl(g), kind='grav', dir=d, sign=sg))
            for n, g, fw in wind:
                lt = nl(g); lt['W' + d + sx_] = s1 * fw
                out.append(dict(name=n, g=g, lat=lt, kind='wind', dir=d, sign=sg))
            for n, g in (('C5e 1.0D+1.0E+0.5L+0.25S', dict(D=1.0, L=0.5, S=0.25)), ('C5e0 1.0D+1.0E', dict(D=1.0))):
                for tg in (1, -1):
                    lt = nl(g); lt['E' + d + sx_] = s1; lt['T' + d + sx_] = s1 * tg
                    out.append(dict(name=n, g=g, lat=lt, kind='seis', dir=d, sign=sg, tors=tg))
    return out


def U2_of(cb, W, D, sysk, clause27, Rd):
    """max storey U2 for this combination (8.4.3.2; 27.1.8 for seismic with Clause 27)."""
    N = max(W); d = cb['dir']; ix = 0 if d == 'X' else 1
    best = 1.0
    for k in range(1, N + 1):
        P = sum(sum(f * W[m][c] for c, f in cb['g'].items()) for m in range(k, N + 1)) * 1e3
        drift = sum(f * (D[c][k][ix] - (D[c][k - 1][ix] if k > 1 else 0.0)) for c, f in cb['lat'].items() if c[0] != 'T')
        V = 0.0
        for c, f in cb['lat'].items():
            if c[0] == 'T': continue
            V += f * VS[c][k]
        if abs(V) < 1e-6 or abs(drift) < 1e-9: continue
        if cb['kind'] == 'seis' and clause27:
            u = 1 + P * Rd * abs(drift) / (abs(V) * H)
        else:
            mf = 0.15 if sysk == 'mrf' else 0.0
            x = P * abs(drift) / (abs(V) * H * (1 - mf))
            u = 1 / (1 - x) if x < 1 else 99.0
        best = max(best, u)
    return best


ALLTAGS = {}   # tag -> number of force components (union over all unit cases)
VS = {}   # storey shears of each lateral unit case: VS[case][k] (N)


def member_forces(F, cb, U2, llr):
    """combined forces for one combination: dict tag -> list"""
    out = {}
    for t in ALLTAGS:
        n = ALLTAGS[t]; v = [0.0] * n; z = (0.0,) * n
        for c, f in cb['g'].items():
            ff = f * llr.get(t, 1.0) if c == 'L' else f
            x = F[c].get(t, z)
            for i in range(n): v[i] += ff * x[i]
        for c, f in cb['lat'].items():
            x = F[c].get(t, z)
            for i in range(n): v[i] += U2 * f * x[i]
        out[t] = v
    return out


# ======================================================================================
# design checks
# ======================================================================================
def col_info(R):
    return {e['tag']: e for e in R.elems if e['kind'] in ('col', 'spec')}


def kappa(m1, m2):
    a, b = abs(m1), abs(m2)
    if max(a, b) < 1e-6: return 0.0
    r = min(a, b) / max(a, b)
    return r if m1 * m2 > 0 else -r          # localForce end moments of equal sign = double curvature


def check_all(v, sec, verbose=False):
    base, site = VARIANTS[v]; sy = sysof(v); st = SITES[site]
    c27 = st['clause27']; sc4 = st['sc'] in ('SC3', 'SC4')
    register(v, sec)
    W = storey_weights(v)
    T = periods(v, W)
    E = esfp(v, W, T)
    dyn = dyn_wind(v, T)
    WF = {d: wind_dyn_forces(v, dyn[d]['Cg'], d) for d in ('X', 'Y')} if dyn['sensitive'] else None
    F, D, C, R, wf = run_units(v, W, E, WF)
    N = R.N
    tonly = v in model.TONLY
    SG = ('+', '-') if tonly else ('',)
    ALLTAGS.clear()
    for c in F:
        for t, x in F[c].items(): ALLTAGS[t] = len(x)
    # storey shears of lateral unit cases
    VS.clear()
    for c in F:
        if c[0] in 'WENT' and c not in ('D',):
            pass
    for d, ix in (('X', 0), ('Y', 1)):
        for sx_ in SG:
            sg = -1 if sx_ == '-' else 1
            VS['W' + d + sx_] = {k: sg * sum(wf[d][m] for m in range(k, N + 1)) for k in range(1, N + 1)}
            VS['E' + d + sx_] = {k: sg * sum(E[d]['F'][m] for m in range(k, N + 1)) * 1e3 for k in range(1, N + 1)}
            for c in ('D', 'L', 'S'):
                VS['N' + d + c + sx_] = {k: sg * sum(0.005 * W[m][c] for m in range(k, N + 1)) * 1e3 for k in range(1, N + 1)}
    import ambient
    cols = col_info(R)
    llr = {t: llr_col(v, R, e) for t, e in cols.items()}
    for e in R.elems:
        if e['kind'] == 'girder': llr[e['tag']] = 0.82
    CB = combos(True, tonly)
    res = dict(variant=v, site=st['name'], system=sy['name'], SC=E['SC'], clause27=c27, periods=T,
               esfp={d: {k: x for k, x in E[d].items() if k != 'F'} for d in ('X', 'Y')}, RdRo=E['RdRo'])
    res['esfp_F'] = {d: {k: round(f, 1) for k, f in E[d]['F'].items()} for d in ('X', 'Y')}
    res['wind_dyn'] = dyn
    # U2 per combination
    U2s = {}
    for i, cb in enumerate(CB):
        U2s[i] = U2_of(cb, W, D, sy['kind'], c27, sy['Rd'])
    res['U2_max_seis'] = round(max(U2s[i] for i, cb in enumerate(CB) if cb['kind'] == 'seis'), 3)
    res['U2_max_wind'] = round(max(U2s[i] for i, cb in enumerate(CB) if cb['kind'] == 'wind'), 3)
    MF = {i: member_forces(F, cb, U2s[i], llr) for i, cb in enumerate(CB)}
    # ---------------- drift ----------------
    dr = {}
    for d, ix in (('X', 0), ('Y', 1)):
        worst = 0.0; Bmax = 0.0; wd = 0.0
        for sx_ in SG:
            Ec, Tc = C['E' + d + sx_], C['T' + d + sx_]
            for tg in (1, -1):
                for k in range(1, N + 1):
                    dl = [abs((Ec[k][n][ix] + tg * Tc[k][n][ix]) - (Ec[k - 1][n][ix] + tg * Tc[k - 1][n][ix])) for n in range(4)]
                    worst = max(worst, max(dl) * E['RdRo'] / IE / H)
                    if sum(dl) > 0: Bmax = max(Bmax, max(dl) / (sum(dl) / 4))
            Dw = D['W' + d + sx_]
            wd = max(wd, max(abs(Dw[k][ix] - (Dw[k - 1][ix] if k > 1 else 0)) for k in range(1, N + 1)) * 0.75 / H)
        dr[d] = dict(seis=round(worst, 5), B=round(Bmax, 3), wind_h_over=round(1 / wd) if wd else None)
    res['drift'] = dr
    fails = []
    if max(dr[d]['seis'] for d in dr) > 0.025: fails.append(('drift', None, max(dr[d]['seis'] for d in dr) / 0.025))
    for d in dr:
        if dr[d]['wind_h_over'] and dr[d]['wind_h_over'] < 500: fails.append(('wind drift ' + d, None, 500 / dr[d]['wind_h_over']))
    if dyn['sensitive']:
        # along-wind acceleration (Commentary): a = 4 pi^2 f0^2 gp sqrt(K s F / (CeH beta)) x mean 10-yr top deflection;
        # q10 taken as 0.75 q50, office comfort limit 2.5% g (1-in-10-yr) - verify both against the Commentaries
        for d, ix in (('X', 0), ('Y', 1)):
            p = dyn[d]
            top = max(abs(D['W' + d + sx_][N][ix]) for sx_ in SG)
            d10 = top / p['Cg'] * 0.75
            a = 4 * math.pi ** 2 * p['f0'] ** 2 * p['gp'] * math.sqrt(p['K'] * p['s'] * p['F'] / (p['CeH'] * p['beta'])) * d10
            p['accel_pct_g'] = round(a / 9810 * 100, 2); p['defl10_mm'] = round(d10, 1)
            if a / 9810 > 0.025: fails.append(('wind accel ' + d, None, a / 9810 / 0.025))
    if dyn.get('very_sensitive'): res['note_wind'] = 'very dynamically sensitive (4.1.7.2(3)): wind tunnel required'
    if c27 and res['U2_max_seis'] > 1.4: fails.append(('U2', None, res['U2_max_seis'] / 1.4))
    if c27 and sc4 and max(dr[d]['B'] for d in dr) > 1.7: res['note_B'] = 'B > 1.7: dynamic analysis required (NBC 4.1.8.7)'
    # ---------------- members ----------------
    mem = {}
    seis_idx = [i for i, cb in enumerate(CB) if cb['kind'] == 'seis']
    grav_seis = [i for i in seis_idx if CB[i]['name'].startswith('C5e ')]
    # gravity part of the seismic combination (no lateral)
    G5 = member_forces(F, dict(g=dict(D=1.0, L=0.5, S=0.25), lat={}), 1.0, llr)
    # ---- columns: elastic strength checks (all variants)
    for t, e in cols.items():
        s = SEC[e['sec']]; i, j, k = e['grid']
        best = (0, None)
        for ci, cb in enumerate(CB):
            f = MF[ci][t]
            Cf = -f[0]
            Mx, My = max(abs(f[1]), abs(f[2])), max(abs(f[3]), abs(f[4]))
            if not e['sx']: Mx, My = My, Mx                       # strong axis along Y: swap to section axes
            kx = kappa(f[1], f[2]) if e['sx'] else kappa(f[3], f[4])
            ky = kappa(f[3], f[4]) if e['sx'] else kappa(f[1], f[2])
            cls = 2 if (t in SPEC_CLASS2.get(v, ()) or e['kind'] == 'spec' and c27 and sy['kind'] == 'mrf') else None
            r, det = s16.beam_column(s, Cf, Mx, My, H, braced=sy['kind'] == 'cbf', kx=kx, ky=ky, cls=cls)
            if r > best[0]: best = (r, dict(det, combo=cb['name'] + ' %s%s' % ('+' if cb['sign'] > 0 else '-', cb['dir']),
                                            Cf=round(Cf / 1e3), Mx=round(Mx / 1e6, 1), My=round(My / 1e6, 1), U2=round(U2s[ci], 3)))
        mem[t] = dict(kind=e['kind'], sec=e['sec'], grid=e['grid'], ratio=round(best[0], 3), gov=best[1])
    # ---- beams/girders: flexure + shear (elastic), all variants
    for e in R.elems:
        if e['kind'] not in ('girder', 'beam', 'infill', 'link'): continue
        t = e['tag']; s = SEC[SEC[e['sec']].get('bare', e['sec'])]
        best = (0, None)
        for ci, cb in enumerate(CB):
            f = MF[ci][t]
            w = sum(fac * e['w'].get(c, 0.0) * (llr.get(t, 1) if c == 'L' else 1) for c, fac in cb['g'].items())
            Mm = w * e['L'] ** 2 / 8 + (f[1] + f[2]) / 2
            Mend = max(abs(f[1]), abs(f[2])); M = max(Mend, abs(Mm)); V = max(abs(f[3]), abs(f[4]))
            cls = s16.w_class(s)
            # sagging: compression flange braced by the deck; hogging at supports: bottom flange over Lu = 3 m
            Mr_end = s16.Mrx(s, 3000.0, 1.75, cls); Mr_mid = s16.Mrx_inplane(s, cls)
            Cf = -f[0]
            if abs(Cf) > 0.02 * s['A'] * FY:
                r, _ = s16.beam_column(s, Cf, M, 0.0, e['L'], braced=True, Lb=3000.0, KLy=3000.0, transverse=True)
            else:
                r = max(Mend / Mr_end, abs(Mm) / Mr_mid)
            r = max(r, V / s16.Vr_w(s))
            if r > best[0]: best = (r, dict(combo=cb['name'] + ' %s%s' % ('+' if cb['sign'] > 0 else '-', cb['dir']),
                                            M=round(M / 1e6, 1), V=round(V / 1e3), N=round(f[0] / 1e3)))
        mem[t] = dict(kind=e['kind'], sec=e['sec'], ratio=round(best[0], 3), gov=best[1], k=e.get('k'), line=e.get('line'), lat=e.get('lat'))
    # ---- braces (elastic + limits)
    for e in R.elems:
        if e['kind'] != 'brace': continue
        t = e['tag']; s = SEC[e['sec']]
        Cr = s16.Cr_hss(s, e['L']); Tr = PHI * s['A'] * FY
        if tonly and model.ton_line(v, e['line']):     # tension-only: compression braces are out of the model; L/r <= 300
            r = max(MF[ci][t][0] / Tr for ci in MF)
            lim = [] if e['L'] / s['r'] <= 300 else ['L/r > 300']
        else:
            r = max(max((-MF[ci][t][0]) / Cr, MF[ci][t][0] / Tr) for ci in MF)
            if c27 and (sy['kind'] == 'cbf' or (sy['kind'] == 'ebf' and model.BUILD[v].get('lay') == 'm' and e['line'] != 'cx')):
                lim = s16.hss_brace_limits(s, e['L'], sc4)
            else:      # EBF braces (27.7.15) and non-Clause-27 braces: KL/r <= 200
                lim = [] if e['L'] / s['r'] <= 200 else ['KL/r > 200']
        mem[t] = dict(kind='brace', sec=e['sec'], ratio=round(r, 3), limits=lim, L=round(e['L']), line=e['line'], k=e['k'])
    # ---- Clause 27 capacity design
    cap = {}
    if c27 and sy['kind'] == 'cbf':
        cap = cbf_capacity(v, R, F, E, G5, MF, CB, mem, llr)
    if c27 and sy['kind'] == 'mrf':
        cap = mrf_capacity(v, R, F, E, G5, MF, CB, mem, llr, W)
    if c27 and sy['kind'] == 'ebf':
        cap = ebf_capacity(v, R, F, D, E, G5, mem)
        if model.BUILD[v].get('lay') == 'm':     # Masoud's E2: the perimeter braces are an LD CBF
            cb_ = cbf_capacity(v, R, F, E, G5, MF, CB, mem, llr, lines=('px', 'py'))
            cap['columns'].update(cb_['columns']); cap['chevron'] = cb_['chevron']
    if c27:
        # 27.1.4 gravity columns: Class 3 minimum; drift compatibility: gravity + RdRo x E moments
        for t, e in cols.items():
            if mem[t].get('cap'): continue
            s = SEC[e['sec']]; g = G5[t]
            cl = s16.w_class(s, -g[0])
            for d in ('X', 'Y'):
                for tg in (1, -1):
                    f = [g[n] + E['RdRo'] * (F['E' + d][t][n] + tg * F['T' + d][t][n]) for n in range(5)]
                    Mx, My = max(abs(f[1]), abs(f[2])), max(abs(f[3]), abs(f[4]))
                    if not e['sx']: Mx, My = My, Mx
                    r, det = s16.beam_column(s, -g[0], Mx, My, H, braced=True)
                    if r > mem[t]['ratio']:
                        mem[t]['ratio'] = round(r, 3)
                        mem[t]['gov'] = dict(det, combo='27.1.4 compat. 1.0D+0.5L+0.25S + RdRo*E%s' % d, Cf=round(-g[0] / 1e3),
                                             Mx=round(Mx / 1e6, 1), My=round(My / 1e6, 1))
            if cl > 3:
                mem[t]['ratio'] = max(mem[t]['ratio'], 1.01); mem[t]['gov'] = dict(mem[t].get('gov') or {}, note='Class 4 (27.1.4)')
    res['members'] = mem
    res['capacity'] = cap
    # ---- C3 summary
    c3t = next(t for t, e in cols.items() if e['kind'] == 'spec')
    res['C3'] = c3_summary(v, F, CB, MF, U2s, c3t, mem, llr)
    res['fails'] = fails
    if tonly: res['tension_only_removed'] = {k: [list(x) for x in s_] for k, s_ in TSKIP.get(v, {}).items()}
    return res


SPEC_CLASS2 = {}


def llr_col(v, R, e):
    """NBC 4.1.5.8: (4) 0.3 + sqrt(9.8/B) for offices etc.; (3) 0.5 + sqrt(20/A) for assembly >= 4.8 kPa, A > 80 m2"""
    import ambient
    if OCC.get(v, {}).get('llr') != '3':
        return ambient.llr_col(R, e)
    i, j, k = e['grid']; b = R.b
    A = model.col_trib(b, i, j) * (R.N - k)
    return min(1.0, 0.5 + math.sqrt(20 / A)) if A > 80 else 1.0


def c3_summary(v, F, CB, MF, U2s, t, mem, llr):
    out = dict(sec=mem[t]['sec'], ratio=mem[t]['ratio'], gov=mem[t]['gov'], cap=mem[t].get('cap'))
    P = lambda g, red=True: sum(f * F[c][t][0] * (llr.get(t, 1) if (c == 'L' and red) else 1) for c, f in g.items())
    s = SEC[mem[t]['sec']]
    Cr = s16.Cr_w(s, H, H)
    loads = {}
    for n, g, red in (('1.4D', dict(D=1.4), True), ('1.25D+1.5L+1.0S', dict(D=1.25, L=1.5, S=1.0), True),
                      ('1.0D+0.5L+0.25S', dict(D=1.0, L=0.5, S=0.25), True), ('D+L', dict(D=1.0, L=1.0), True),
                      ('D+0.5L (reduced L)', dict(D=1.0, L=0.5), True), ('D+0.25L (unreduced L)', dict(D=1.0, L=0.25), False),
                      ('D+0.25L (reduced L)', dict(D=1.0, L=0.25), True), ('D+0.25L+0.25S (unreduced L)', dict(D=1.0, L=0.25, S=0.25), False),
                      ('D', dict(D=1.0), True)):
        p = -P(g, red) / 1e3
        loads[n] = dict(P=round(p), ratio=round(p * 1e3 / Cr, 3))
    out['axial_loads'] = loads; out['Cr'] = round(Cr / 1e3); out['llr'] = round(llr.get(t, 1), 3)
    return out


# ---------------- CBF capacity design (27.6 -> 27.5) ----------------
def brace_prob(s, L):
    Tp = s['A'] * RYFY_HSS
    Crp = s16.Cr_hss(s, L, fy=RYFY_HSS, phi=1.0)
    return Tp, min(Tp, 1.2 * Crp), min(0.2 * Tp, Crp)


def cbf_capacity(v, R, F, E, G5, MF, CB, mem, llr, lines=None):
    """braced-bay columns and chevron beams for probable brace forces (lines: only the braces of these lines)."""
    b = R.b; N = R.N
    node_g = {t: g for g, t in R.grid.items()}
    braces = [e for e in R.elems if e['kind'] == 'brace' and (lines is None or e['line'] in lines)]
    cols = col_info(R)
    colmap = {e['grid']: t for t, e in cols.items()}
    out = dict(columns={}, chevron={})
    # vertical force on column nodes from braces at probable resistance, per direction & sign & scenario
    for d in ('X', 'Y'):
        for sg in (1, -1):
            for scen in ('Cprob', "C'prob"):
                down = {}                        # (i, j, k) -> downward force (N) at column node
                unb = {}                         # chevron midspan node -> net downward force
                for e in braces:
                    if (e['line'] in ('py', 'cy')) != (d == 'Y'):
                        continue                       # only braces acting in the direction of loading
                    f_el = sg * F['E' + d][e['tag']][0]
                    s = SEC[e['sec']]; Tp, Cp, Cpp = brace_prob(s, e['L'])
                    P = Tp if f_el > 0 else -(Cp if scen == 'Cprob' else Cpp)     # tension +
                    a, c = R.nodes[e['n1']], R.nodes[e['n2']]
                    L = math.dist(a, c)
                    for n_self, n_oth in ((e['n1'], e['n2']), (e['n2'], e['n1'])):
                        g = node_g.get(n_self)
                        if g is None: continue
                        x0, x1 = R.nodes[n_self], R.nodes[n_oth]
                        uz = (x1[2] - x0[2]) / L               # unit vector from node toward other end (z)
                        Fz = P * uz                            # force on node from brace (tension pulls toward other end)
                        i2, j, k = g
                        if i2 % 2 == 0:
                            down[(i2 // 2, j, k)] = down.get((i2 // 2, j, k), 0.0) - Fz
                        else:
                            unb[(i2, j, k)] = unb.get((i2, j, k), 0.0) - Fz
                # chevron unbalanced load -> half to each column of the bay (beam simply supported)
                for (i2, j, k), Pv in unb.items():
                    if k == 0: continue          # V braces of storey 1 meet at the foundation
                    for ic in ((i2 - 1) // 2, (i2 + 1) // 2):
                        down[(ic, j, k)] = down.get((ic, j, k), 0.0) + Pv / 2
                    if scen == "C'prob":
                        key = (i2, j, k); prev = out['chevron'].get(key, 0.0)
                        out['chevron'][key] = max(prev, abs(Pv))
                # column storey k axial = sum of node forces at levels >= k
                for (i, j, kk), t in colmap.items():
                    if not cols[t].get('bb'):
                        cols[t]['bb'] = any(((i, j, m) in down) for m in range(N + 1))
                for (i, j, k), t in colmap.items():
                    if not cols[t]['bb']: continue
                    Pprob = sum(down.get((i, j, m), 0.0) for m in range(k, N + 1))
                    Pel = -sg * F['E' + d][t][0]
                    Pcap = E['RdRo'] * max(-sg * (F['E' + d][t][0] + F['T' + d][t][0]), -sg * (F['E' + d][t][0] - F['T' + d][t][0]))
                    Pseis = min(Pprob, Pcap)          # compression; capped at RdRo = 1.0 forces (27.1.2.2(b))
                    rec = out['columns'].setdefault(t, dict(grid=(i, j, k), Cf=0.0))
                    Cf = -G5[t][0] + Pseis
                    if Cf > rec['Cf']:
                        rec.update(Cf=Cf, Pprob=Pprob, Pcap=Pcap, d=d, case='%s %s%s' % (scen, '+' if sg > 0 else '-', d))
    # check braced-bay columns: Cf + elastic moments of the seismic combo + 0.2ZFy in braced-bay direction
    for t, rec in out['columns'].items():
        e = cols[t]; s = SEC[e['sec']]; i, j, k = rec['grid']
        bay_x = rec['d'] == 'X'                          # braced bay in the X-Z plane
        g = G5[t]
        Mx, My = max(abs(g[1]), abs(g[2])), max(abs(g[3]), abs(g[4]))
        if not e['sx']: Mx, My = My, Mx
        if bay_x == e['sx']:
            extra = 0.2 * s['Zx'] * FY; r, det = s16.beam_column(s, rec['Cf'], Mx, My, H, braced=True, extra_x=extra)
        else:   # braced-bay moment about the weak axis
            r, det = s16.beam_column(s, rec['Cf'], Mx, My + 0.2 * s['Zy'] * FY, H, braced=True, ky=-1.0)
        c = s16.w_class(s, rec['Cf'])
        if c > 2 and e['kind'] == 'spec':
            det['note'] = 'specimen W310x97 taken as Class 2 (flange b/2t 9.9 vs 7.8; project assumption)'
        elif c > 2: r = max(r, 1.01); det['note'] = 'Class %d, 27.5.5.3 requires Class 1/2' % c
        rec.update(ratio=round(r, 3), det=det)
        if r > mem[t]['ratio']:
            mem[t]['ratio'] = round(r, 3); mem[t]['gov'] = dict(det, combo='27.5.5 capacity ' + rec['case'], Cf=round(rec['Cf'] / 1e3))
        mem[t]['cap'] = True
        rec['Cf'] = round(rec['Cf'] / 1e3); rec['Pprob'] = round(rec['Pprob'] / 1e3); rec['Pcap'] = round(rec['Pcap'] / 1e3)
    out['columns'] = {str(k): v for k, v in out['columns'].items()}
    # chevron beams: gravity without brace support + unbalanced load at midspan (27.5.2.4)
    gird = [e for e in R.elems if e['kind'] == 'girder' and e.get('bay') and e.get('k')]
    chev = {}
    ld = model.LOADS[v]
    for (i2, j, k), Pu in out['chevron'].items():
        roof = k == N
        q = 1.0 * (ld['Droof'] if roof else ld['D']) + 0.5 * (0 if roof else ld['L']) + 0.25 * (ld['S'] if roof else 0)
        trib = (b['sx'] / 2) * (b['sy'] / 2) * (1 if j in (0, b['ny']) else 2) / 1e6      # m2 to the midspan node
        Pg = q * trib * 1e3
        L = b['sx']
        Mf = (Pg + Pu) * L / 4
        e = next(x for x in gird if x['bay'] == ((i2 - 1) // 2, j) and x['k'] == k)
        s = SEC[SEC[e['sec']].get('bare', e['sec'])]
        # axial from brace horizontal components ~ (T + C') cos(theta) / 2
        br = [x for x in R.elems if x['kind'] == 'brace' and (R.grid[(i2, j, k)] in (x['n1'], x['n2']))]
        Nh = 0.0
        for x in br:
            Tp, Cp, Cpp = brace_prob(SEC[x['sec']], x['L'])
            Nh += (Tp + Cpp) / 2 * (b['sx'] / 2) / x['L'] / 2
        r, det = s16.beam_column(s, Nh, Mf, 0.0, L, braced=True, kx=0.0, Lb=L / 2, KLy=L / 2, transverse=True)
        if s16.w_class(s, Nh) > 2: r = max(r, 1.01)
        chev[str((i2, j, k))] = dict(sec=e['sec'], Pg=round(Pg / 1e3), Punb=round(Pu / 1e3), Mf=round(Mf / 1e6), N=round(Nh / 1e3), ratio=round(r, 3))
        t = e['tag']
        line = model.brace_line(b, ((i2 - 1) // 2, j), ((i2 + 1) // 2, j))
        for x in gird:
            if x['bay'] == ((i2 - 1) // 2, j) and x['k'] == k and r > mem[x['tag']]['ratio']:
                mem[x['tag']]['ratio'] = round(r, 3); mem[x['tag']]['gov'] = dict(combo='27.5.2.4 chevron', Mf=round(Mf / 1e6), Punb=round(Pu / 1e3))
                mem[x['tag']]['chev'] = (line, k)
    out['chevron'] = chev
    return out


# ---------------- EBF capacity design (27.7, simplified) ----------------
def link_props(s, e):
    Vp = 0.55 * s['w'] * s['d'] * FY; Mp = s['Zx'] * FY
    rho = e * Vp / Mp
    gam = 0.08 if rho <= 1.6 else 0.02 if rho >= 2.6 else 0.08 - 0.06 * (rho - 1.6)
    return Vp, Mp, rho, gam


def ebf_capacity(v, R, F, D, E, G5, mem):
    """Type D EBF with the links between C3 and the brace points (e from C3 on both gridlines).
    Link: Vf <= phi Vp (Vp = 0.55 w d Fy), Mf <= phi Mp, rotation gamma = (L/e) theta_p <= 0.08 (shear link),
    theta_p = RdRo x elastic storey drift / hs. Members outside the link (braces, beam outside the link, braced-bay
    columns incl. C3) take gravity + alpha x E, alpha = 1.3 Ry Vp / V_E(link) (27.7.15-27.7.16), alpha <= RdRo."""
    b = R.b; N = R.N; ee = b['e']; L = b['sx']
    cols = col_info(R)
    links = [x for x in R.elems if x['kind'] == 'link']
    out = dict(links={}, braces={}, beams={}, columns={})
    alpha = {}                                   # (line, k) -> overstrength factor
    for x in links:
        s = SEC[SEC[x['sec']].get('bare', x['sec'])]; t = x['tag']; ln, k = x['line'], x['k']
        d = 'X' if ln in ('cx', 'px') else 'Y'; ix = 0 if d == 'X' else 1
        Vp, Mp, rho, gmax = link_props(s, ee)
        VE = max(abs(F['E' + d][t][3]), abs(F['E' + d][t][4]))
        Vf = max(abs(G5[t][3]), abs(G5[t][4])) + VE + max(abs(F['T' + d][t][3]), abs(F['T' + d][t][4]))
        Mf = max(abs(G5[t][1]) + abs(F['E' + d][t][1]), abs(G5[t][2]) + abs(F['E' + d][t][2]))
        dr = abs(D['E' + d][k][ix] - (D['E' + d][k - 1][ix] if k > 1 else 0.0)) / H
        th = E['RdRo'] / IE * dr; gam = L / ee * th
        Vprob = 1.3 * 0.55 * s['w'] * s['d'] * RYFY_W
        # E multiplier at which the link reaches 1.3 Ry Vp, per sign of E (gravity shear adds on one side)
        vg, ve = G5[t][3], F['E' + d][t][3]
        for sg in (1, -1):
            vs = sg * ve
            a_s = (Vprob * (1 if vs > 0 else -1) - vg) / vs if abs(vs) > 1e-6 else E['RdRo']
            a_s = min(E['RdRo'], max(1.0, a_s))
            alpha[(ln, k, sg)] = max(alpha.get((ln, k, sg), 0.0), a_s)
        a = max(alpha[(ln, k, 1)], alpha[(ln, k, -1)])
        r = max(Vf / (PHI * Vp), Mf / (PHI * Mp), gam / gmax, 1.01 if s16.w_class(s) > 1 else 0.0)
        out['links'][str((ln, k, x['n1']))] = dict(line=ln, k=k, sec=x['sec'], Vf=round(Vf / 1e3), phiVp=round(PHI * Vp / 1e3),
                                                   Mf=round(Mf / 1e6), rho=round(rho, 2), gamma=round(gam, 4),
                                                   gamma_max=gmax, alpha=round(a, 2), ratio=round(r, 3))
        if r > mem[t]['ratio']:
            mem[t]['ratio'] = round(r, 3); mem[t]['gov'] = dict(combo='27.7 link', Vf=round(Vf / 1e3), gamma=round(gam, 4))
    # braces and beams outside the links of the same line and storey
    llines = {x['line'] for x in links}
    for x in R.elems:
        if x['kind'] not in ('brace', 'girder', 'beam') or not x.get('line') or not x.get('k'): continue
        if x['line'] not in llines: continue
        t = x['tag']; ln, k = x['line'], x['k']; d = 'X' if ln in ('cx', 'px') else 'Y'
        a = max(alpha.get((ln, k, 1), E['RdRo']), alpha.get((ln, k, -1), E['RdRo']))
        if x['kind'] == 'brace':
            s = SEC[x['sec']]
            P = G5.get(t, (0,))[0]; Cf = Tf = 0.0
            for sg in (1, -1):
                for tg in (1, -1):
                    a_s = alpha.get((ln, k, sg), E['RdRo'])
                    f = P + sg * a_s * (F['E' + d][t][0] + tg * F['T' + d][t][0])
                    Cf = max(Cf, -f); Tf = max(Tf, f)
            r = max(Cf / s16.Cr_hss(s, x['L']), Tf / (PHI * s['A'] * FY))
            out['braces'][str((ln, k, t))] = dict(sec=x['sec'], Cf=round(Cf / 1e3), alpha=round(a, 2), ratio=round(r, 3))
            what = '27.7.15 brace'
        else:
            s = SEC[SEC[x['sec']].get('bare', x['sec'])]
            g = G5[t]; f = F['E' + d][t]
            Nf = abs(g[0]) + a * abs(f[0]); Mf = max(abs(g[1]) + a * abs(f[1]), abs(g[2]) + a * abs(f[2]))
            r, _ = s16.beam_column(s, Nf, Mf, 0.0, x['L'], braced=True, Lb=x['L'], KLy=x['L'], transverse=True)
            out['beams'][str((ln, k, t))] = dict(sec=x['sec'], N=round(Nf / 1e3), Mf=round(Mf / 1e6), alpha=round(a, 2), ratio=round(r, 3))
            what = '27.7.15 beam outside link'
        if r > mem[t]['ratio']:
            mem[t]['ratio'] = round(r, 3); mem[t]['gov'] = dict(combo=what, alpha=round(a, 2))
    # braced-bay columns: gravity + alpha_col x E (alpha_col = mean over the storeys above), Class 1/2
    bc = {p for bay in model.brace_bays(v, b) for p in bay}
    for t, e in cols.items():
        i, j, k = e['grid']
        if (i, j) not in bc: continue
        s = SEC[e['sec']]; g = G5[t]; best = (0.0, None)
        for d in ('X', 'Y'):
            ln = ('cx' if j == b['ny'] // 2 else 'px' if j in (0, b['ny']) else None) if d == 'X' else \
                 ('cy' if i == b['nx'] // 2 else 'py' if i in (0, b['nx']) else None)
            for tg in (1, -1):
                for sg in (1, -1):
                    al = [alpha[(ln, m, sg)] for m in range(k, N + 1) if (ln, m, sg) in alpha]
                    if not al: continue
                    a = sum(al) / len(al)
                    f = [g[n] + sg * a * (F['E' + d][t][n] + tg * F['T' + d][t][n]) for n in range(5)]
                    Cf = -f[0]
                    if Cf <= 0: continue
                    Mx, My = max(abs(f[1]), abs(f[2])), max(abs(f[3]), abs(f[4]))
                    if not e['sx']: Mx, My = My, Mx
                    r, det = s16.beam_column(s, Cf, Mx, My, H, braced=True)
                    if s16.w_class(s, Cf) > 2 and not (e['kind'] == 'spec'): r = max(r, 1.01)
                    if r > best[0]:
                        best = (r, dict(det, combo='27.7.16 column, alpha %.2f, %s%s' % (a, '+' if sg > 0 else '-', d),
                                        Cf=round(Cf / 1e3), Mx=round(Mx / 1e6, 1), My=round(My / 1e6, 1)))
        if best[1]:
            out['columns'][str(e['grid'])] = dict(sec=e['sec'], ratio=round(best[0], 3), **{k_: best[1][k_] for k_ in ('combo', 'Cf', 'Mx', 'My')})
            mem[t]['cap'] = True
            if best[0] > mem[t]['ratio']:
                mem[t]['ratio'] = round(best[0], 3); mem[t]['gov'] = best[1]
    return out


# ---------------- MRF capacity design (27.3 -> 27.2) ----------------
def mrf_capacity(v, R, F, E, G5, MF, CB, mem, llr, W):
    Rsh = 1.0 if sysof(v).get('ld') else 1.1          # LD: Mb,prob with Rsh = 1.0 (S16 27.4.2.2)
    """Type MD MRF capacity design (27.3 -> 27.2). Every unreleased beam end is a moment connection, to the column
    flange (strong axis) or to the web (weak axis). Columns in moment frames in both directions are checked with the
    projected beam capacities about both axes acting together (NBC 4.1.8.15(7), concurrent yielding)."""
    b = R.b; N = R.N
    cols = col_info(R)
    colmap = {e['grid']: t for t, e in cols.items()}
    n2g = {t: g for g, t in R.grid.items()}
    grav = model.GRAVCOL.get(v, ())
    chk = model.ORIENT.get(v) == 'checker'
    def rigid(i, j, d):
        if (i, j) in grav: return False
        if not chk: return True                    # 'repo' and 'alt': every unreleased end is a moment connection
        sx = model.strong_x(v, i, j)
        return sx if d == 'X' else not sx
    joints = {}                                     # (i, j, k, dir) -> list of beams with a moment connection there
    for e in R.elems:
        if e.get('lat') is False:                  # gravity line in an MFLINES building: shear tabs, not
            continue                                # moment connections -> no 27.3/27.2 joint, no SCWB there
        if e['kind'] == 'girder' and e.get('half'):
            for n in e['ends']:
                g = n2g.get(n)
                if g and g[0] % 2 == 0 and rigid(g[0] // 2, g[1], 'X'):
                    joints.setdefault((g[0] // 2, g[1], g[2], 'X'), []).append(e)
        if e['kind'] == 'beam':
            for n in e['ends']:
                g = n2g.get(n); i, j, k = g[0] // 2, g[1], g[2]
                if rigid(i, j, 'Y'):
                    joints.setdefault((i, j, k, 'Y'), []).append(e)
    out = dict(joints={}, base={}, colstab={})
    for (i, j, k, d), bl in joints.items():
        tc = colmap[(i, j, k)]; sc = SEC[cols[tc]['sec']]
        strong = (d == 'X') == model.strong_x(v, i, j)
        half = sc['d'] / 2 if strong else sc['b'] / 2           # column centreline to connection face
        tot = totf = Vnet = 0.0
        for e in bl:
            s = SEC[SEC[e['sec']].get('bare', e['sec'])]
            if RBS.get(v):
                rb = rbs(s); Mbp = Rsh * RYFY_W * rb['Z']; xh = rb['x']
            else:
                Mbp = Rsh * RYFY_W * s['Zx']; xh = s['d'] / 2
            bxs = b.get('bx', [b['sx']] * b['nx']); bys = b.get('by', [b['sy']] * b['ny'])
            span = bxs[e['bay'][0]] if d == 'X' else bys[e['jj']]
            if d == 'X':
                bi = e['bay'][0]; ii = bi + 1 if bi == i else bi; far = rigid(ii, j, 'X')
            else:
                jj = e['jj'] + 1 if e['jj'] == j else e['jj']; far = rigid(i, jj, 'Y')
            Lp = span - 2 * half - 2 * xh
            Vs = Mbp * (2 if far else 1) / Lp
            Vh = Vs + abs(G5[e['tag']][3])
            tot += Mbp + Vh * (xh + half); totf += Mbp + Vh * xh; Vnet += Vs
        out['joints'][(i, j, k, d)] = dict(n=len(bl), strong=strong, Mpr=tot, Mface=totf, Vnet=Vnet if len(bl) == 1 else 0.0,
                                           db=max(SEC[SEC[e['sec']].get('bare', e['sec'])]['d'] for e in bl),
                                           tf=max(SEC[SEC[e['sec']].get('bare', e['sec'])]['t'] for e in bl))
    def Cf_col(i, j, k):
        P = -G5[colmap[(i, j, k)]][0]
        for m in range(k, N + 1):
            for d in ('X', 'Y'):
                jt = out['joints'].get((i, j, m, d))
                if jt: P += jt['Vnet']
        return P
    def Mrc_p(t, Cf, strong):
        s = SEC[cols[t]['sec']]; Mp = (s['Zx'] if strong else s['Zy']) * FY; Cy = s['A'] * FY
        return min(PHI * Mp, 1.18 * PHI * Mp * (1 - Cf / (PHI * Cy)))
    for (i, j, k, d), jt in out['joints'].items():
        tb = colmap[(i, j, k)]; ta = colmap.get((i, j, k + 1))
        Cb = Cf_col(i, j, k); Ca = Cf_col(i, j, k + 1) if ta else 0.0
        sb = SEC[cols[tb]['sec']]; sa = SEC[cols[ta]['sec']] if ta else None
        Mrc = Mrc_p(tb, Cb, jt['strong']) + (Mrc_p(ta, Ca, jt['strong']) if ta else 0.0)
        jt['scwb'] = round(jt['Mpr'] / Mrc, 3) if k < N else None
        jt['doubler_mm'] = 0.0
        if jt['strong']:          # panel zone (27.2.4.2 a)
            Vf = jt['Mface'] / (jt['db'] - jt['tf']) - jt['Mpr'] / H
            ac = 1.0 if Cb / (PHI * sb['A'] * FY) <= 0.4 else math.sqrt(max(0.0, 1 - (Cb / (PHI * sb['A'] * FY)) ** 2))
            jt['doubler_mm'] = max(0.0, round(Vf / (0.61 * ac * PHI * (sb['d'] - sb['t']) * FY) - sb['w'], 1))
        I = 'Ix' if jt['strong'] else 'Iy'
        sh = sb[I] / (sb[I] + (sa[I] if sa else 0.0))
        jt['Mb_col'] = jt['Mpr'] * sh; jt['Ma_col'] = jt['Mpr'] - jt['Mb_col']; jt['Cf_below'] = Cb
    # column stability (27.2.3.2), both axes together (4.1.8.15(7))
    for (i, j, k), t in colmap.items():
        e = cols[t]; s = SEC[e['sec']]
        M = {}
        for strong in (True, False):
            dd = [d for d in ('X', 'Y') if ((d == 'X') == model.strong_x(v, i, j)) == strong]
            top = out['joints'].get((i, j, k, dd[0])); bot = out['joints'].get((i, j, k - 1, dd[0]))
            Mt = top['Mb_col'] if top else 0.0
            if k == 1:
                ix = (1 if strong else 3) if e['sx'] else (3 if strong else 1)
                Mbm = max(abs(MF[ci][t][ix]) for ci, cb in enumerate(CB) if cb['kind'] == 'seis') if (top or bot) else 0.0
            else:
                Mbm = bot['Ma_col'] if bot else 0.0
            M[strong] = (Mt, Mbm, bool(top or bot))
        if not (M[True][2] or M[False][2]):
            continue
        Cf = Cf_col(i, j, k)
        g = G5[t]
        Mx = max(M[True][0], M[True][1]) if M[True][2] else max(abs(g[1]), abs(g[2])) if e['sx'] else max(abs(g[3]), abs(g[4]))
        My = max(M[False][0], M[False][1]) if M[False][2] else max(abs(g[3]), abs(g[4])) if e['sx'] else max(abs(g[1]), abs(g[2]))
        cls = 2 if e['kind'] == 'spec' else None
        r, det = s16.beam_column(s, Cf, Mx, My, H, braced=False, cls=cls)
        if sysof(v).get('ld'):      # 27.4 does not invoke 27.2.3.2: LD columns are checked for the elastic combinations
            r = 0.0                 # (RdRo = 2.6) plus the strong-column rule of 27.2.3.3 (scwb below)
        c = s16.w_class(s, Cf)
        if c > 2 and e['kind'] != 'spec': r = max(r, 1.01); det['note'] = 'Class %d column (27.2.3.1 needs 1/2)' % c
        rec = dict(Cf=round(Cf / 1e3), Mx=round(Mx / 1e6), My=round(My / 1e6), ratio=round(r, 3), det=det)
        out['colstab'][str((i, j, k))] = rec
        if r > mem[t]['ratio']:
            mem[t]['ratio'] = round(r, 3); mem[t]['gov'] = dict(det, combo='27.2.3.2 column stability (both axes)', Cf=rec['Cf'], Mx=rec['Mx'], My=rec['My'])
        for d in ('X', 'Y'):
            top = out['joints'].get((i, j, k, d))
            if top and top.get('scwb') and top['scwb'] > mem[t].get('scwb', 0): mem[t]['scwb'] = top['scwb']
            if top and top['doubler_mm'] > mem[t].get('doubler_mm', 0): mem[t]['doubler_mm'] = top['doubler_mm']
        mem[t]['cap'] = True
        if k == 1 and not sysof(v).get('ld'):        # base-hinge axial limits: MD/D only (not in 27.4)
            Pg = -G5[t][0]; AFy = s['A'] * FY
            ext = i in (0, b['nx']) or j in (0, b['ny'])
            Pmax = max(-MF[ci][t][0] for ci, cb in enumerate(CB) if cb['kind'] == 'seis')
            lim = dict(grav=round(Pg / (0.30 * AFy), 3), ext=round(Pmax / (0.50 * AFy), 3) if ext else None, L_ry=round(H / s['ry'], 1))
            out['base'][str((i, j))] = lim
            worst = max(lim['grav'], lim['ext'] or 0)
            if worst > 1: mem[t]['axial_limit'] = worst
    out['joints'] = {str(k): dict(n=v_['n'], axis='strong' if v_['strong'] else 'weak', Mpr=round(v_['Mpr'] / 1e6),
                                  scwb=v_['scwb'], doubler_mm=v_['doubler_mm'], Cf=round(v_['Cf_below'] / 1e3)) for k, v_ in out['joints'].items()}
    for e in R.elems:
        if e['kind'] in ('girder', 'beam') and RBS.get(v):
            s = SEC[SEC[e['sec']].get('bare', e['sec'])]
            Mend = max(max(abs(MF[ci][e['tag']][1]), abs(MF[ci][e['tag']][2])) for ci in MF)
            r = Mend / (PHI * rbs(s)['Z'] * FY)
            if r > mem[e['tag']]['ratio']:
                mem[e['tag']]['ratio'] = round(r, 3); mem[e['tag']]['gov'] = dict(combo='RBS section, end moment', M=round(Mend / 1e6))
        if e['kind'] in ('girder', 'beam'):
            s = SEC[SEC[e['sec']].get('bare', e['sec'])]
            if s16.w_class(s) > 2:
                mem[e['tag']]['ratio'] = max(mem[e['tag']]['ratio'], 1.01); mem[e['tag']]['note'] = 'beam not Class 1/2'
    return out


# ======================================================================================
# sizing
# ======================================================================================
def tiers(N, n=2):
    return [list(range(a, min(a + n, N + 1))) for a in range(1, N + 1, n)]


def col_type(i, j, b):
    ex = i in (0, b['nx']); ey = j in (0, b['ny'])
    return 'corner' if ex and ey else 'edge' if ex or ey else 'int'


def initial(v):
    base, site = VARIANTS[v]; b = dict(model.BUILD[v]); N = b['N']
    sec = dict(col={}, beam={}, brace={}, chev={}, mfbeam={}, groups={})
    if base == 'S2':
        for i in range(b['nx'] + 1):
            for j in range(b['ny'] + 1):
                for k in range(1, N + 1):
                    sec['col'][(i, j, k)] = 'W310x97'
        for d in ('X', 'Y'):
            for k in range(1, N + 1):
                sec['beam'][(d, k)] = BEAMMIN.get(v) or ('W410x60' if k < N else 'W360x39')
                if v in model.MFLINES:
                    sec['mfbeam'][(d, k)] = 'W410x60'
    else:
        for i in range(b['nx'] + 1):
            for j in range(b['ny'] + 1):
                for k in range(1, N + 1):
                    sec['col'][(i, j, k)] = 'W310x97'
        for line in ('cx', 'cy', 'px', 'py'):
            for g in range(3):
                sec['brace'][(line, g)] = ['HS152x152x9.5', 'HS127x127x9.5', 'HS102x102x9.5'][g]
            for k in range(1, N + 1):
                sec['chev'][(line, k)] = 'W410x46'
    sec['col'][(b['nx'] // 2, b['ny'] // 2, 1)] = C3SEC.get(v, 'W310x97')
    return sec


def col_group(v, i, j, k, b):
    base = VARIANTS[v][0]; N = b['N']
    tier = (k - 1) // 2
    if base == 'S2':
        if (i, j, k) == (b['nx'] // 2, b['ny'] // 2, 2):
            return ('c', 'c3above', 0)          # column above the specimen: sized separately (stiffness share at level 1)
        return ('c', col_type(i, j, b), tier)
    if (i, j, k) == (b['nx'] // 2, b['ny'] // 2, 2):
        return ('c', 'c3above', 0)
    bc = {p for bay in model.brace_bays(v, b) for p in bay}
    t = ('bc%d%d' % (i, j)) if (i, j) in bc else col_type(i, j, b)
    return ('c', t, tier)


def bump(lst, cur, n=1):
    if cur in lst:
        return lst[min(len(lst) - 1, lst.index(cur) + n)]
    key = 'Ix' if lst is BEAMS else 'A'          # same ordering as the list
    a = SEC[cur][key]
    return next((x for x in lst if SEC[x][key] > a), lst[-1])


def design(v, maxit=40, verbose=True):
    base, site = VARIANTS[v]; b = dict(model.BUILD[v]); N = b['N']
    sec = initial(v)
    ic, jc = b['nx'] // 2, b['ny'] // 2
    fixed = {(ic, jc, 1)}
    hist = []
    if sysof(v)['kind'] == 'ebf':
        # size each link (and its beam) to the link shear demand: the lightest Class 1 W with Vf <= 0.95 phi Vp, so the
        # link overstrength that the braces, beams and columns must resist stays near 1.3 Ry / phi (27.7)
        for _ in range(3):
            r0 = check_all(v, sec)
            need = {}
            for L_ in r0['capacity']['links'].values():
                g_ = (L_['line'], (L_['k'] - 1) // 2); need[g_] = max(need.get(g_, 0.0), L_['Vf'] * 1e3)
            for (line, g), Vf in need.items():
                pick = next((n for n in LINKS if PHI * 0.55 * SEC[n]['w'] * SEC[n]['d'] * FY * 0.95 >= Vf
                             and SEC[n]['Zx'] >= 0.6e6 * 0 + 5.0e5), LINKS[-1])
                for (ln, k) in list(sec['chev']):
                    if ln == line and (k - 1) // 2 == g: sec['chev'][(ln, k)] = pick
            if verbose: print(v, 'links', sorted({x for x in sec['chev'].values()}), flush=True)
    for it in range(maxit):
        res = check_all(v, sec)
        mem = res['members']
        changes = set()
        # columns
        for t, m in mem.items():
            if m['kind'] in ('col', 'spec'):
                i, j, k = m['grid']
                bad = m['ratio'] > 1.0 or m.get('scwb', 0) > 1.0 or m.get('axial_limit', 0) > 1.0
                if bad and (i, j, k) not in fixed:
                    g_ = col_group(v, i, j, k, b); changes.add(g_)
                    NEED[g_] = max(NEED.get(g_, 0), m['ratio'])
                if bad and (i, j, k) in fixed and k < N and base == 'S2':
                    if SITES[site]['clause27'] and m.get('cap'):
                        changes.add(col_group(v, i, j, k + 1, b))      # capacity design: column above C3 takes more moment
                    else:
                        changes.add(('c', 'int', 0)); changes.add(('c', 'edge', 0))   # elastic: stiffer neighbours take more storey shear
                        changes.add(('b', 'XY', 0))                                      # and stiffer storey 1-2 beams reduce drift
        # beams
        for t, m in mem.items():
            if (m['kind'] == 'infill' or (m['kind'] == 'beam' and base == 'S01' and not m.get('line'))) and m['ratio'] > 1.0:
                changes.add(('inf',)); NEED[('inf',)] = max(NEED.get(('inf',), 0), m['ratio'])
        for t, m in mem.items():
            if m['kind'] in ('girder', 'beam', 'link') and m['ratio'] > 1.0 and not (m['kind'] == 'beam' and base == 'S01' and not m.get('line')):
                if base == 'S2':
                    grp_ = 'mb' if (m.get('lat') and v in model.MFLINES) else 'b'
                    changes.add((grp_, 'XY', (m['k'] - 1) // 2))
                elif m.get('line'):
                    g_ = ('chev', m['line'], (m['k'] - 1) // 2); changes.add(g_)
                    NEED[g_] = max(NEED.get(g_, 0), m['ratio'])
                elif m.get('chev'):
                    g_ = ('chev', m['chev'][0], (m['k'] - 1) // 2); changes.add(g_)
                    NEED[g_] = max(NEED.get(g_, 0), m['ratio'])
                elif m['kind'] == 'girder' and base == 'S01':     # gravity girders of braced buildings
                    changes.add(('gird',)); NEED[('gird',)] = max(NEED.get(('gird',), 0), m['ratio'])
        for t, m in mem.items():
            if m['kind'] == 'brace' and (m['ratio'] > 1.0 or any(('b/t' in x or '> 200' in x or '> 300' in x or 'KL/r' in x) for x in m['limits'])):
                changes.add(('brace', m['line'], min(2, (m['k'] - 1) * 3 // N)))
        # drift
        for name, _, r in res['fails']:
            if name in ('drift', 'U2') or name.startswith(('wind drift', 'wind accel')):
                if base == 'S2':
                    for tier_ in range((N + 1) // 2):
                        changes.add(('mb' if v in model.MFLINES else 'b', 'XY', tier_))
                        if name.endswith('Y'):                                # Y stiffness: column weak-axis bending
                            for ty in ('int', 'edge', 'corner'): changes.add(('c', ty, tier_))
                else:
                    for line in ('cx', 'cy', 'px', 'py'):
                        for g in range(3): changes.add(('brace', line, g))
                    if sysof(v)['kind'] == 'ebf':
                        for g in range((N + 1) // 2):
                            for line in ('cx', 'cy', 'px', 'py'): changes.add(('chev', line, g))
        hist.append(dict(it=it, n_fail=len(changes), C3=res['C3']['ratio'], fails=res['fails']))
        if verbose:
            print(v, 'it', it, 'changes', sorted(map(str, changes))[:8], 'C3', res['C3']['ratio'], 'drift', res['drift'], flush=True)
        if not changes:
            break
        before = json.dumps({d_ + str(k): x for d_ in ('col', 'beam', 'brace', 'chev', 'mfbeam') for k, x in sec[d_].items()}, sort_keys=True) + sec.get('infill', '') + (sec.get('gird') or '')
        apply_changes(v, sec, changes, b); NEED.clear()
        after = json.dumps({d_ + str(k): x for d_ in ('col', 'beam', 'brace', 'chev', 'mfbeam') for k, x in sec[d_].items()}, sort_keys=True) + sec.get('infill', '') + (sec.get('gird') or '')
        if before == after:
            break                     # remaining failures cannot be fixed by resizing (e.g. the fixed C3 section)
    res['infill'] = sec.get('infill', 'W310x33')
    res['gird'] = sec.get('gird')
    res['gravity_C3'] = v in GRAV_C3
    res['occupancy'] = OCC.get(v, {}).get('name', 'office D')
    res['sections'] = {'col': {str(k): s for k, s in sec['col'].items()}, 'beam': {str(k): s for k, s in sec['beam'].items()},
                       'brace': {str(k): s for k, s in sec['brace'].items()}, 'chev': {str(k): s for k, s in sec['chev'].items()},
                       'mfbeam': {str(k): s for k, s in sec.get('mfbeam', {}).items()}}
    res['history'] = hist
    res['RBS'] = bool(RBS.get(v))
    res['converged'] = not changes
    return res, sec


BR_OF = {}
NEED = {}       # group -> worst ratio this iteration (for proportional resizing)


def bump_to(lst, cur, factor, prop):
    """next section in lst (after cur) whose property reaches factor x the current value"""
    tgt = SEC[cur][prop] * factor
    i = lst.index(cur) if cur in lst else -1
    for x in lst[i + 1:]:
        if SEC[x].get(prop, 0) >= tgt:
            return x
    return lst[-1]


def apply_changes(v, sec, changes, b):
    base = VARIANTS[v][0]; N = b['N']
    ic, jc = b['nx'] // 2, b['ny'] // 2
    for ch in changes:
        if ch[0] == 'c':
            _, typ, tier = ch
            f = min(2.0, max(1.0, NEED.get(ch, 1.0)))
            for (i, j, k), s in list(sec['col'].items()):
                if (i, j, k) == (ic, jc, 1): continue
                if col_group(v, i, j, k, b) == ch:
                    sec['col'][(i, j, k)] = bump_to(COLS, s, f ** 0.8, 'A') if f > 1.1 else bump(COLS, s)
        elif ch[0] in ('b', 'mb'):
            grp = 'beam' if ch[0] == 'b' else 'mfbeam'
            _, _, tier = ch
            for (d, k), s in list(sec[grp].items()):
                if (k - 1) // 2 == tier:
                    sec[grp][(d, k)] = bump(BEAMS, s)
        elif ch[0] == 'gird':
            cur = sec.get('gird') or 'W410x46'; f = min(2.0, max(1.0, NEED.get(ch, 1.0)))
            sec['gird'] = bump_to(BEAMS_Z, cur, f, 'Zx')
        elif ch[0] == 'inf':
            cur = sec.get('infill', 'W310x33'); f = min(2.0, max(1.0, NEED.get(ch, 1.0)))
            sec['infill'] = bump_to(INF_LIST, cur, f, 'Zx')
        elif ch[0] == 'chev':
            _, line, g = ch
            f = min(2.5, max(1.0, NEED.get(ch, 1.0)))
            for (ln, k), s in list(sec['chev'].items()):
                if ln == line and (k - 1) // 2 == g:
                    sec['chev'][(ln, k)] = bump_to(BEAMS_Z, s, f, 'Zx') if f > 1.05 else bump(BEAMS_Z, s)
        elif ch[0] == 'brace' and len(ch) == 3:
            _, line, g = ch
            sec['brace'][(line, g)] = bump(HSSB, sec['brace'][(line, g)])
    # keep columns of S01 braced bays constant over 2 storeys (27.5.5.3): tiers already 2 storeys


def finish(v, res):
    os.makedirs('out', exist_ok=True)
    def clean(o):
        if isinstance(o, dict): return {str(k): clean(x) for k, x in o.items()}
        if isinstance(o, (list, tuple)): return [clean(x) for x in o]
        if isinstance(o, float): return round(o, 4)
        return o
    json.dump(clean(res), open(f'out/design_{v}.json', 'w'), indent=1)


if __name__ == '__main__':
    keys = sys.argv[1:] or list(VARIANTS)
    for v in keys:
        # map brace sections back to their (line, group) for bumping
        res, sec = design(v)
        finish(v, res)
        print(v, 'converged', res['converged'], 'C3', res['C3']['ratio'], res['C3']['gov'])
