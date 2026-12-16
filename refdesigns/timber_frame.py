"""Mass timber braced frame, office (loads and construction after the CUrisk O12-CLT office (Zhang, Mehaffey & Hadjisophocleous 2015, Carleton):
54 m x 54 m, 12 storeys, glulam columns and beams, 5-ply CLT floors with topping, office occupancy, Winnipeg wind.

Structural assumptions (CUrisk gives the architecture only):
  - 9 x 9 bays of 6 m, 12 storeys x 3.5 m = 42 m (NBC 2020 encapsulated mass timber limit), central core = bays 3-5.
  - Glulam columns (D.Fir-L 16c-E) continuous, pinned bases; glulam girders (24f-E) along X carry the CLT (one-way
    span in Y), ties along Y; every beam end on Masoud's T01 rotational spring (5e8 N mm/rad); CLT = rigid diaphragm.
  - Braces: glulam 16c-E, pinned, steel knife plate + 3/4 in dowels (O86 12.4), designed for the brace force.
  - C3 = Masoud's specimen, Spruce-Pine glulam 297 x 298 (f_c 25.2, E 10 300), ground storey at grid (2, 4).
  - Loads (Masoud T01): D 4.26 kPa floor / 2.35 roof, L 2.4 (office, NBC 4.1.5.9 reduction on columns), S 1.72,
    glulam self-weight 4.9 kN/m3; wind NBC 2020 Dynamic Procedure (designs.dyn_wind constants, damping 2 % timber).
  - O86:24 checks per o86_timber_basis.md; NBC 2020 Table 4.1.8.9: timber braced frames, SC1 Winnipeg: no height limit.

Layouts (gridline-C equivalent = line j = 4 through C3):
  P   perimeter chevrons, bays 3-5 of the four facades (low restraint, timber S0/S1)
  K   core bracing only: chevrons in the outer core bays (3 and 5) of the four core walls
  C   P + chevrons in the two bays beside C3 on line j = 4 (timber S1W)
  V   P + braces from the outer column bases of the two bays beside C3 up to C3's top every storey (timber S1V)

    python timber_frame.py [P K C V]   -> out/timber_<layout>.json
"""
import json, math, sys, os, re
import numpy as np
import openseespy.opensees as ops

NX = NY = 4; S = 6000.0; N = 4; H = 3500.0
H1 = 3810.0                 # first-storey height for every model (user rule); H = height of the storeys above


def Z(k):                   # elevation of floor k (mm)
    return 0.0 if k <= 0 else H1 + (k - 1) * H


def Hk(k):                  # height of storey k (mm)
    return H1 if k == 1 else H
C3 = (2, 2)
BAYS = [S] * NX; XC = [i * S for i in range(NX + 1)]; PL = NX * S       # bay widths (same in X and Y), grid coordinates, plan size


LATMAT = 'glulam'          # lateral system material: 'glulam' braces, 'steel' (HSS braces + W braced-bay columns, S16), 'concrete' walls
_SEC = None


def steel_sec():
    global _SEC
    if _SEC is None:
        import model as _m
        _SEC = _m.SEC
    return _SEC


def hss_list():
    S_ = steel_sec(); return sorted([n for n in S_ if n.startswith('HS') and 'bt' in S_[n] and S_[n]['b'] >= 89], key=lambda n: S_[n]['A'])


def wcol_list():
    S_ = steel_sec(); return sorted([n for n in S_ if (n.startswith('W250x') or n.startswith('W310x')) and 'Iy' in S_[n]], key=lambda n: S_[n]['A'])


def s16_Cr(A, r, KL, Fy=350.0, n=1.34, E=200000.0, phi=0.9):
    """CSA S16-24 13.3.1: Cr = phi A Fy (1 + lambda^2n)^(-1/n)"""
    lam = KL / r * math.sqrt(Fy / (math.pi ** 2 * E))
    return phi * A * Fy * (1 + lam ** (2 * n)) ** (-1.0 / n)


WALL = dict(fc=35.0, fy=400.0, t0=200, aw=0.7, rho=0.0025, cover=50.0)
BARS = [(2, 15), (4, 15), (4, 20), (6, 20), (6, 25), (8, 25), (10, 25), (8, 30), (10, 30), (12, 30), (12, 35)]
BAR_A = {10: 100, 15: 200, 20: 300, 25: 500, 30: 700, 35: 1000}


def wall_Mr(t, Lw, Pf, As_end):
    """CSA A23.3-24 10.1 / 10.9 rectangular wall: distributed vertical bars rho 0.0025 + end bars As_end at each end
    (centroid 150 mm from the wall end); eps_cu 0.0035, alpha1/beta1 per 10.1.7, phi_c 0.65, phi_s 0.85. Pf compression +."""
    fc, fy = WALL['fc'], WALL['fy']; a1 = max(0.67, 0.85 - 0.0015 * fc); b1 = max(0.67, 0.97 - 0.0025 * fc)
    nst = 20; As_d = WALL['rho'] * t * Lw / nst
    bars = [((m + 0.5) * Lw / nst, As_d) for m in range(nst)] + [(150.0, As_end), (Lw - 150.0, As_end)]
    def forces(c):
        C = 0.65 * a1 * fc * t * min(b1 * c, Lw); Mc = C * (Lw / 2 - min(b1 * c, Lw) / 2)
        F = C; Mm = Mc
        for x, A in bars:
            eps = 0.0035 * (c - x) / c; fs = max(-fy, min(fy, 2e5 * eps)); Fs = 0.85 * A * fs
            F += Fs; Mm += Fs * (Lw / 2 - x)
        return F, Mm
    lo, hi = 1.0, 3 * Lw
    for _ in range(60):
        c = (lo + hi) / 2
        if forces(c)[0] > Pf: hi = c
        else: lo = c
    return forces((lo + hi) / 2)[1]


def wall_check(e, f, sec):
    t, Lw = e['t'], e['Lw']; fc, fy = WALL['fc'], WALL['fy']
    ipM, ipV = (4, 2) if e['ax'] == 'X' else (5, 1)
    Pf = f[0]; Mf = max(abs(f[ipM]), abs(f[ipM + 6])); Vf = abs(f[ipV])
    dv = 0.8 * Lw
    Vr = min(0.65 * 0.18 * math.sqrt(fc) * t * dv + 0.85 * WALL['rho'] * t * fy * dv / math.tan(math.radians(35)),
             0.25 * 0.65 * fc * t * dv)                                   # A23.3 11.3.4/11.3.5, theta 35, beta 0.18
    rv = Vf / Vr
    Pr0 = 0.8 * (0.65 * 0.8 * fc * t * Lw + 0.85 * WALL['rho'] * t * Lw * fy)
    if Pf > Pr0: return 9.9
    key = (e['ax'], tier(e['k']))
    for nb, db in BARS:
        As = nb * BAR_A[db]
        rm = Mf / max(1.0, wall_Mr(t, Lw, Pf, As))
        if rm <= 1.0: break
    e.setdefault('env', {}); prev = e['env'].get('bars', (0, 0))
    if BARS.index((nb, db)) > BARS.index(prev) if prev in BARS else True: e['env']['bars'] = (nb, db)
    e['env']['Mf'] = max(e['env'].get('Mf', 0), Mf); e['env']['Vf'] = max(e['env'].get('Vf', 0), Vf); e['env']['Vr'] = Vr
    e['env']['Pmin'] = min(e['env'].get('Pmin', 1e12), Pf); e['env']['Pmax'] = max(e['env'].get('Pmax', -1e12), Pf)
    return max(rv, rm, Pf / Pr0)


TBEAM = None     # steel beam (W shape) continuous over C3 on its X gridline, moment-fixed into the walls on that line


def steel_beam_check(e, f, wf):
    """CSA S16-24 13.5 (laterally supported by the CLT deck) and 13.4.1.1 shear; moment diagram from end forces + UDL"""
    s_ = steel_sec()[e['sn']]; L = e['L']
    best = None
    for q in (wf, -wf):
        Mx = lambda x, q=q: -f[5] + f[1] * x + q * x * x / 2
        err = abs(Mx(L) - f[11])
        if best is None or err < best[0]: best = (err, Mx)
    Mx = best[1]
    Mmax = max(abs(Mx(L * m / 40)) for m in range(41))
    Mr = 0.9 * s_['Zx'] * 350.0; Vr = 0.9 * 0.66 * 350.0 * s_['d'] * s_['w']
    return max(Mmax / Mr, max(abs(f[1]), abs(f[7])) / Vr)


def wall_summary(M, ratio, sec):
    out = {}
    for t, e in M.el.items():
        if e['kind'] != 'wall': continue
        key = f"{e['ax']}{e['ln']}b{e['bay']}"; v = e.get('env', {})
        if e['k'] == 1 or key not in out:
            out.setdefault(key, {})
        out[key][e['k']] = dict(ratio=round(ratio[t][0], 3), gov=ratio[t][1], end_bars='%d-%dM' % v.get('bars', (0, 0)), Mf_kNm=round(v.get('Mf', 0) / 1e6),
                                Vf_kN=round(v.get('Vf', 0) / 1e3), Vr_kN=round(v.get('Vr', 0) / 1e3), Pf_range_kN=[round(v.get('Pmin', 0) / 1e3), round(v.get('Pmax', 0) / 1e3)])
    return dict(t_mm=sec['wt'], Lw='bay length', fc=WALL['fc'], fy=WALL['fy'], distributed='rho_v = rho_h = 0.0025 each way (A23.3 14.1.8), 2 curtains',
                stiffness='0.7 Ig in-plane (A23.3 21.2.5.2 style), Ec = 4500 sqrt(f\'c)', walls=out)


def trib1(i):
    """tributary width of grid line i (half of each adjacent bay)"""
    return (BAYS[i - 1] / 2 if i > 0 else 0.0) + (BAYS[i] / 2 if i < NX else 0.0)


def configure(nx=4, s=6000.0, n=4, h=3500.0, bays=None):
    """square plan of nx x nx bays (all s mm, or the list bays, same in X and Y), n storeys of h mm; C3 = the centre column"""
    global NX, NY, S, N, H, C3, BAYS, XC, PL
    NX = NY = nx; S = s; N = n; H = h; C3 = (nx // 2, nx // 2)
    BAYS = list(bays) if bays else [s] * nx
    XC = [sum(BAYS[:i]) for i in range(nx + 1)]; PL = XC[-1]


GAM = 4.9e-6                           # glulam self-weight, N/mm3
LD = dict(D=4.26e-3, Droof=2.35e-3, L=2.4e-3, S=1.72e-3)          # N/mm2 (Masoud T01)
KSPR = 5.0e8                           # beam-end rotational spring, N mm/rad (Masoud T01)
Q50 = 0.45                             # Winnipeg
SPEC = dict(b=297.0, d=298.0, fc=25.2, E=10300.0)                  # Masoud's glulam specimen (Spruce-Pine)

GR = {  # O86:24 Table 7.2 (standard term, dry), MPa
    '16c-E': dict(fb=14.0, fv=2.0, fc=30.2, fcb=30.2, ftn=20.4, ftg=15.3, E=12400.0),
    '24f-E': dict(fb=30.6, fbn=23.0, fv=2.0, fc=30.2, fcb=30.2, ftn=20.4, ftg=15.3, E=12800.0),
}
COLS = [(175, 190), (215, 190), (215, 228), (265, 228), (265, 266), (265, 304), (315, 304), (315, 342), (365, 380),
        (365, 418), (365, 456), (365, 532), (365, 608), (365, 684), (365, 760), (365, 836), (365, 912)]
BEAMS = sorted({(b, 38 * n) for b in (175, 215, 265) for n in range(8, 33)}, key=lambda s: (s[0] * s[1], s[1]))


def nid(i, j, k):
    return k * 1000 + j * 10 + i + 1


# ---------------------------------------------------------------- layout
def brace_bays(lay):
    """(kind, axis, line, bay): P = chevrons in the middle half of the four facades (2 of 4 bays = Masoud's S01
    perimeter layout; 4 of 8 bays); C = P + chevrons in the two bays beside C3 on its X gridline (timber twin of steel S1W)"""
    nb = max(2, NX // 2); mid = list(range(NX // 2 - nb // 2, NX // 2 + nb // 2))   # middle half of each facade
    if lay in ('PO', 'RO'):           # PO/RO: facade chevrons in the 2nd bay from each corner (the long outer bays), symmetric
        mid = [1, NX - 2]; lay = 'R' if lay == 'RO' else 'P'
    out = []
    for ln in (0, NY):
        for bay in mid: out.append(('ch', 'X', ln, bay))
    for ln in (0, NX):
        for bay in mid: out.append(('ch', 'Y', ln, bay))
    KMIN.clear()
    if lay[0] == 'W':
        lay = lay.replace('WPCB', 'WPC')                 # concrete shear walls (LATMAT = 'concrete'); WP: one wall per facade bay in the middle half;
        out = [('wall',) + o[1:] for o in out]      # WPC: WP + walls on C3's X gridline in the two END bays (not touching C3)
        if lay == 'WPC': out += [('wall', 'X', C3[1], 0), ('wall', 'X', C3[1], NX - 1)]
        return out
    if lay in ('C', 'C2'):            # C2: same, but the two bays beside C3 are braced from storey 2 up (open storey 1)
        out += [('ch', 'X', C3[1], C3[0] - 1), ('ch', 'X', C3[1], C3[0])]
        if lay == 'C2': KMIN.update({out[-1]: 2, out[-2]: 2})
    if lay == 'R':                    # R: full-height reversed diagonals beside C3 (every storey)
        out += [('r', 'X', C3[1], C3[0] - 1), ('r', 'X', C3[1], C3[0])]
    if lay == 'D' or (lay[0] == 'D' and lay[1:].isdigit()):      # D: one diagonal per bay beside C3, outer column base -> C3's column line; D2/D3 from storey 2/3 up
        out += [('v', 'X', C3[1], C3[0] - 1), ('v', 'X', C3[1], C3[0])]
        if lay != 'D': KMIN.update({out[-1]: int(lay[1:]), out[-2]: int(lay[1:])})
    return out


KMIN = {}


def col_class(i, j, lay, bb):
    if (i, j) == C3: return 'spec'
    for kind, ax, ln, bay in bb:
        ends = [(bay, ln), (bay + 1, ln)] if ax == 'X' else [(ln, bay), (ln, bay + 1)]
        if (i, j) in ends: return 'wall' if kind == 'wall' else 'br'
    if i in (0, NX) and j in (0, NY): return 'cor'
    if i in (0, NX) or j in (0, NY): return 'edge'
    return 'int'


def tier(k):
    return (k - 1) // 3


# ---------------------------------------------------------------- model
class Model:
    pass


def build(sec, lay, with_c3=True, mass=False):
    """sec: dict(col={(class,tier):(b,d)}, gx={tier:(b,d)}, gy=(b,d), br={(ax,tier):(b,d)})"""
    ops.wipe(); ops.model('basic', '-ndm', 3, '-ndf', 6)
    M = Model(); M.el = {}; M.bb = brace_bays(lay); M.masters = {}
    for k in range(N + 1):
        for j in range(NY + 1):
            for i in range(NX + 1):
                ops.node(nid(i, j, k), XC[i], XC[j], Z(k))
                if k == 0: ops.fix(nid(i, j, k), *((1, 1, 1, 1, 1, 1) if ((not with_c3 and (i, j) == C3) or col_class(i, j, lay, M.bb) == 'wall') else (1, 1, 1, 0, 0, 0)))
    ops.geomTransf('Linear', 1, 1, 0, 0)       # columns
    ops.geomTransf('Linear', 2, 0, 1, 0)       # X beams: local y = -Z
    ops.geomTransf('Linear', 3, 1, 0, 0)       # Y beams: local y = +Z
    E16, E24 = GR['16c-E']['E'], GR['24f-E']['E']; G = E16 / 16.0
    tag = 1
    for k in range(1, N + 1):
        for j in range(NY + 1):
            for i in range(NX + 1):
                cl = col_class(i, j, lay, M.bb)
                if cl == 'spec' and k == 1:
                    if not with_c3: continue
                    b, d, E = SPEC['b'], SPEC['d'], SPEC['E']
                elif cl == 'wall':
                    continue
                elif cl == 'br' and LATMAT == 'steel':
                    sn = sec['scol'][tier(k)]; s_ = steel_sec()[sn]
                    ops.element('elasticBeamColumn', tag, nid(i, j, k - 1), nid(i, j, k), s_['A'], 2e5, 7.7e4, s_['J'], s_['Iy'], s_['Ix'], 1)
                    M.el[tag] = dict(kind='col', cl=cl, k=k, i=i, j=j, b=s_['b'], d=s_['d'], L=Hk(k), mat='steel', sn=sn)
                    tag += 1; continue
                else:
                    b, d = sec['col'][('int' if cl == 'spec' else cl, tier(k))]; E = E16
                A = b * d; Iz = b * d ** 3 / 12; Iy = d * b ** 3 / 12; J = 0.141 * max(b, d) * min(b, d) ** 3
                ops.element('elasticBeamColumn', tag, nid(i, j, k - 1), nid(i, j, k), A, E, E / 16, J, Iy, Iz, 1)
                M.el[tag] = dict(kind='spec' if (cl == 'spec' and k == 1) else 'col', cl=cl, k=k, i=i, j=j, b=b, d=d, L=Hk(k))
                tag += 1
    # beams: split chevron bays at midspan
    chev = {(ax, ln, bay) for kind, ax, ln, bay in M.bb if kind == 'ch'}
    mid = {}; mtag = 900000
    spr = 800000; ntag = 500000
    ops.uniaxialMaterial('Elastic', 9, KSPR)
    ops.uniaxialMaterial('Elastic', 8, 1e15)
    c3line = {nid(C3[0], C3[1], k) for k in range(1, N + 1)}
    def beam(n1, n2, ax, b, d, grp, k, w):
        """pinned beam ends (Masoud's 5e8 N mm/rad springs are < 1 % of a fixed end); only in the K_NS model
        (C3 removed) the ends on C3's column line keep the springs, otherwise C3's top would be a mechanism"""
        nonlocal tag, ntag, spr
        if TBEAM and grp == 'gx' and ax == 'X' and LATMAT == 'concrete':
            (x1, y1, _), (x2, y2, _) = ops.nodeCoord(n1), ops.nodeCoord(n2)
            if abs(y1 - XC[C3[1]]) < 1 and min(x1, x2) >= XC[C3[0] - 1] - 1 and max(x1, x2) <= XC[C3[0] + 1] + 1:
                s_ = steel_sec()[TBEAM]
                w = dict(w, D=w['D'] - GAM * b * d + 77e-6 * s_['A'])
                ops.element('elasticBeamColumn', tag, n1, n2, s_['A'], 2e5, 7.7e4, s_['J'], s_['Iy'], s_['Ix'], 2)
                M.el[tag] = dict(kind='beam', grp='tb', ax=ax, k=k, b=s_['b'], d=s_['d'], L=math.dist(ops.nodeCoord(n1), ops.nodeCoord(n2)), w=w, mat='steel', sn=TBEAM)
                tag += 1; return
        A = b * d; Iz = b * d ** 3 / 12; Iy = d * b ** 3 / 12; J = 0.141 * d * b ** 3
        ends, rel = [], 0
        for pos, n in enumerate((n1, n2)):
            if n >= 900000:
                ends.append(n); continue
            if not with_c3 and n in c3line:
                x, y, z = ops.nodeCoord(n)
                ntag += 1; ops.node(ntag, x, y, z)
                if ax == 'X':
                    ops.equalDOF(n, ntag, 1, 2, 3, 4); ops.element('zeroLength', spr, n, ntag, '-mat', 9, 9, '-dir', 5, 6)
                else:
                    ops.equalDOF(n, ntag, 1, 2, 3, 5); ops.element('zeroLength', spr, n, ntag, '-mat', 9, 9, '-dir', 4, 6)
                spr += 1; ends.append(ntag)
            else:
                ends.append(n); rel |= (1 if pos == 0 else 2)
        args = ['-releasez', rel, '-releasey', rel] if rel else []
        ops.element('elasticBeamColumn', tag, ends[0], ends[1], A, E24, E24 / 16, J, Iy, Iz, 2 if ax == 'X' else 3, *args)
        M.el[tag] = dict(kind='beam', grp=grp, ax=ax, k=k, b=b, d=d, L=math.dist(ops.nodeCoord(ends[0]), ops.nodeCoord(ends[1])), w=w)
        tag += 1
    for k in range(1, N + 1):
        tr = tier(k)
        for j in range(NY + 1):           # X girders carry the CLT (one-way in Y)
            trib = trib1(j)
            for i in range(NX):
                b, d = sec['gx'][tr]
                q = (LD['Droof'] if k == N else LD['D'])
                w = dict(D=q * trib + GAM * b * d, L=(0 if k == N else LD['L']) * trib, S=(LD['S'] if k == N else 0) * trib)
                if ('X', j, i) in chev:
                    b, d = sec['gb'][tr]
                    w = dict(D=q * trib + GAM * b * d, L=(0 if k == N else LD['L']) * trib, S=(LD['S'] if k == N else 0) * trib)
                    mtag += 1; ops.node(mtag, (XC[i] + XC[i + 1]) / 2, XC[j], Z(k)); mid[('X', j, i, k)] = mtag
                    beam(nid(i, j, k), mtag, 'X', b, d, 'gb', k, w); beam(mtag, nid(i + 1, j, k), 'X', b, d, 'gb', k, w)
                else:
                    beam(nid(i, j, k), nid(i + 1, j, k), 'X', b, d, 'gx', k, w)
        for i in range(NX + 1):           # Y ties
            for j in range(NY):
                b, d = sec['gy']
                w = dict(D=GAM * b * d, L=0.0, S=0.0)
                if ('Y', i, j) in chev:
                    b, d = sec['gb'][tr]; w = dict(D=GAM * b * d, L=0.0, S=0.0)
                    mtag += 1; ops.node(mtag, XC[i], (XC[j] + XC[j + 1]) / 2, Z(k)); mid[('Y', i, j, k)] = mtag
                    beam(nid(i, j, k), mtag, 'Y', b, d, 'gb', k, w); beam(mtag, nid(i, j + 1, k), 'Y', b, d, 'gb', k, w)
                else:
                    beam(nid(i, j, k), nid(i, j + 1, k), 'Y', b, d, 'gy', k, w)
    # braces (pinned trusses)
    ops.uniaxialMaterial('Elastic', 7, GR['16c-E']['E'])
    ops.uniaxialMaterial('Elastic', 6, 2.0e5)
    Ec = 4500 * math.sqrt(WALL['fc']); M.wallW = {k: 0.0 for k in range(1, N + 1)}
    for kind, ax, ln, bay in M.bb:
        if kind != 'wall': continue
        t_ = sec['wt']; Lw = XC[bay + 1] - XC[bay]; xc = (XC[bay] + XC[bay + 1]) / 2
        cn = {}
        for k in range(N + 1):
            mtag += 1; x_, y_ = (xc, XC[ln]) if ax == 'X' else (XC[ln], xc)
            ops.node(mtag, x_, y_, Z(k)); cn[k] = mtag
            if k == 0: ops.fix(mtag, 1, 1, 1, 1, 1, 1)
        Ig_in = t_ * Lw ** 3 / 12; Ig_out = Lw * t_ ** 3 / 12; A_ = t_ * Lw
        Iy_, Iz_ = (Ig_in, Ig_out) if ax == 'X' else (Ig_out, Ig_in)
        for k in range(1, N + 1):
            ops.element('elasticBeamColumn', tag, cn[k - 1], cn[k], A_, Ec, Ec / 2.4, Ig_out * 3, WALL['aw'] * Iy_, WALL['aw'] * Iz_, 1)
            M.el[tag] = dict(kind='wall', ax=ax, ln=ln, bay=bay, k=k, t=t_, Lw=Lw, L=Hk(k), i=-1, j=-1); tag += 1
            M.wallW[k] += 24e-6 * A_ * Hk(k)
            ends = [nid(bay, ln, k), nid(bay + 1, ln, k)] if ax == 'X' else [nid(ln, bay, k), nid(ln, bay + 1, k)]
            for en in ends:        # rigid in-plane arms: wall centreline -> wall-end grid nodes (beams frame in there)
                ops.element('elasticBeamColumn', tag, cn[k], en, 1e7, Ec, Ec, 1e14, 1e14, 1e14, 2 if ax == 'X' else 3)
                M.el[tag] = dict(kind='link', k=k); tag += 1
        M.wallc = getattr(M, 'wallc', []) + [cn]
    for kind, ax, ln, bay in M.bb:
        if kind == 'wall': continue
        for k in range(KMIN.get((kind, ax, ln, bay), 1), N + 1):
            bkey = ('C', tier(k)) if (kind in ('r', 'v') and ('C', tier(k)) in sec['br']) else (ax, tier(k))
            if LATMAT == 'steel':
                hn_ = sec['br'][bkey]; b = d = None
            else:
                b, d = sec['br'][bkey]
            def bn(a, kk):        # node at position a along the line
                return nid(a, ln, kk) if ax == 'X' else nid(ln, a, kk)
            if kind == 'ch':
                top = mid[(ax, ln, bay, k)]; pairs = [(bn(bay, k - 1), top), (bn(bay + 1, k - 1), top)]
            elif kind == 'r':     # 'r' (reversed): from C3's line at the floor below up to the outer column at the floor above
                outer = bay if bay < C3[0] else bay + 1
                pairs = [(bn(C3[0], k - 1), bn(outer, k))]
            else:                 # 'v': from the outer column base of the bay up to C3's top
                outer = bay if bay < C3[0] else bay + 1
                pairs = [(bn(outer, k - 1), bn(C3[0], k))]
            for a, c in pairs:
                if LATMAT == 'steel':
                    s_ = steel_sec()[hn_]
                    ops.element('truss', tag, a, c, s_['A'], 6)
                    M.el[tag] = dict(kind='brace', ax=ax, ln=ln, bay=bay, k=k, b=None, d=None, L=math.dist(ops.nodeCoord(a), ops.nodeCoord(c)), bkey=bkey, mat='steel', sn=hn_)
                else:
                    ops.element('truss', tag, a, c, b * d, 7)
                    M.el[tag] = dict(kind='brace', ax=ax, ln=ln, bay=bay, k=k, b=b, d=d, L=math.dist(ops.nodeCoord(a), ops.nodeCoord(c)), bkey=bkey)
                tag += 1
    # rigid diaphragms
    for k in range(1, N + 1):
        m = 700000 + k; ops.node(m, PL / 2, PL / 2, Z(k)); ops.fix(m, 0, 0, 1, 1, 1, 0)
        slaves = [nid(i, j, k) for j in range(NY + 1) for i in range(NX + 1) if with_c3 or (i, j) != C3] + [v for (a, l, bb_, kk), v in mid.items() if kk == k]
        ops.rigidDiaphragm(3, m, *slaves); M.masters[k] = m
        if mass:
            Wk = (LD['Droof'] if k == N else LD['D']) * PL * PL
            mk = Wk / 9810.0
            ops.mass(m, mk, mk, 0, 0, 0, mk * PL ** 2 / 6)
    M.mid = mid
    return M


def solve():
    ops.constraints('Transformation'); ops.numberer('RCM'); ops.system('UmfPack')
    ops.test('NormDispIncr', 1e-8, 10); ops.algorithm('Linear'); ops.integrator('LoadControl', 1.0)
    ops.analysis('Static'); ok = ops.analyze(1)
    if ok != 0: raise RuntimeError('analysis failed')


def run_case(M, case, Fw=None, ax=None):
    ops.timeSeries('Constant', 1); ops.pattern('Plain', 1, 1)
    if case in ('D', 'L', 'S'):
        for t, e in M.el.items():
            if e['kind'] == 'beam':
                w = e['w'][case]
                if w: ops.eleLoad('-ele', t, '-type', '-beamUniform', w if e['ax'] == 'X' else -w, 0.0)
            elif case == 'D' and e['kind'] in ('col', 'spec'):
                pass
        if case == 'D':
            for t, e in M.el.items():
                if e['kind'] == 'wall':
                    ops.load(ops.eleNodes(t)[1], 0, 0, -24e-6 * e['t'] * e['Lw'] * e['L'], 0, 0, 0)
            for t, e in M.el.items():
                if e['kind'] in ('col', 'spec'):
                    n = ops.eleNodes(t)[1]; ops.load(n, 0, 0, -GAM * e['b'] * e['d'] * e['L'], 0, 0, 0)
    elif case == 'W':
        for k, F in Fw.items():
            ops.load(M.masters[k], F if ax == 'X' else 0.0, F if ax == 'Y' else 0.0, 0, 0, 0, 0)
    elif case == 'T':           # storey torques (N mm) at the diaphragm masters
        for k, Mz in Fw.items():
            ops.load(M.masters[k], 0, 0, 0, 0, 0, Mz)
    elif case == 'unit':        # 1 kN down at C3's top
        ops.load(nid(C3[0], C3[1], 1), 0, 0, -1000.0, 0, 0, 0)
    solve()
    out = {}
    for t, e in M.el.items():
        if e['kind'] == 'brace':
            out[t] = [ops.eleResponse(t, 'axialForce')[0]]
        else:
            out[t] = list(ops.eleResponse(t, 'localForce'))
    drift = {k: (ops.nodeDisp(M.masters[k], 1), ops.nodeDisp(M.masters[k], 2)) for k in M.masters}
    uz = ops.nodeDisp(nid(C3[0], C3[1], 1), 3)
    ops.remove('loadPattern', 1); ops.remove('timeSeries', 1); ops.reset(); ops.wipeAnalysis()
    return out, drift, uz


# ---------------------------------------------------------------- wind (NBC 2020 Dynamic Procedure)
def dyn_wind(T):
    K = 0.08; V = 39.2 * math.sqrt(Q50); Ht = Z(N) / 1000.0; VH = V * (Ht / 10.0) ** 0.14
    CeH = max(1.0, (Ht / 10.0) ** 0.28); beta = 0.02
    out = {}
    for d in ('X', 'Y'):
        f0 = 1.0 / T[d]; w = PL / 1000.0
        x = np.linspace(1e-4, 914.0 / Ht, 4000)
        B = 4.0 / 3.0 * float(np.trapezoid(1.0 / (1 + x * Ht / 457.0) / (1 + x * w / 122.0) * x / (1 + x * x) ** (4.0 / 3.0), x))
        sz = math.pi / 3.0 / (1 + 8 * f0 * Ht / (3 * VH)) / (1 + 10 * f0 * w / VH)
        x0 = 1220.0 * f0 / VH; Fg = x0 * x0 / (1 + x0 * x0) ** (4.0 / 3.0)
        sig = math.sqrt(K / CeH * (B + sz * Fg / beta)); nu = f0 * math.sqrt(sz * Fg / (sz * Fg + beta * B))
        gp = math.sqrt(2 * math.log(3600 * nu)) + 0.577 / math.sqrt(2 * math.log(3600 * nu))
        sens = f0 < 1.0 or Ht > 60 or Ht > 4 * w
        out[d] = dict(f0=round(f0, 3), Cg=round(1 + gp * sig, 2) if sens else 2.0, proc='dynamic' if sens else 'static',
                      very_sensitive=bool(f0 <= 0.25 or Ht > 6 * w))
    return out


def wind_forces(Cg, ax, proc):
    Bw = PL; q = Q50 * 1e-3; out = {}
    for k in range(1, N + 1):
        z = Z(k) / 1000.0
        Ce = max(1.0, (z / 10) ** 0.28) if proc == 'dynamic' else max(0.9, (z / 10) ** 0.2)
        out[k] = q * Ce * Cg * 1.3 * Bw * (Hk(k) / 2 + (Hk(k + 1) / 2 if k < N else 0.0))
    return out


# ---------------------------------------------------------------- O86 checks
def KD_perm(PD, PLS):
    """5.3.2.2: K_D for standard-term combinations when the long-term load dominates"""
    if PLS <= 0: return 0.65
    if PD > PLS: return max(0.65, 1.0 - 0.5 * math.log10(PD / PLS))
    return 1.0


def comp_res(b, d, L, fc, E, KD, phi=0.8):
    Fc = fc * KD; A = b * d; Z = b * d * L * 1e-9
    KZ = min(1.0, 0.68 * Z ** -0.13)
    Cc = max(L / b, L / d)
    KC = 1.0 / (1.0 + Fc * KZ * Cc ** 3 / (35 * 0.87 * E))
    return phi * Fc * A * KZ * KC, Cc


def euler(b, d, L, E):
    return math.pi ** 2 * 0.87 * E * min(b * d ** 3, d * b ** 3) / 12 / L ** 2


def col_check(e, f, KD, fc, E):
    """7.5.8 + 7.5.12; localForce: f[0] > 0 = compression at node i"""
    Pc = max(0.0, f[0]); T = max(0.0, -f[0])
    Mz = max(abs(f[5]), abs(f[11])); My = max(abs(f[4]), abs(f[10]))
    b, d, L = e['b'], e['d'], e['L']
    Pr, Cc = comp_res(b, d, L, fc, E, KD)
    if Cc > 50: return 9.9
    fb = GR['16c-E']['fb'] * KD
    Mrz = 0.9 * fb * b * d * d / 6; Mry = 0.9 * fb * d * b * b / 6
    if Pc > 0:
        amp = 1.0 / max(1e-3, 1 - Pc / euler(b, d, L, E))
        return (Pc / Pr) ** 2 + (Mz / Mrz + My / Mry) * amp
    return T / (0.9 * GR['16c-E']['ftg'] * KD * b * d) + Mz / Mrz + My / Mry


def beam_check(e, f, KD):
    b, d, L = e['b'], e['d'], e['L']
    w = e['wf']                              # factored UDL for this combination (N/mm)
    # pinned-spring beam: max moment = end shear x distance - w x^2/2, max at x = V1/w
    x = min(L, abs(f[1]) / w) if w > 0 else L / 2
    M = abs(f[1]) * x - w * x * x / 2 + abs(f[5])
    KZ = min(1.3, (130 / b) ** 0.1 * (610 / d) ** 0.1 * (9100 / L) ** 0.1)
    Mr = 0.9 * GR['24f-E']['fb'] * KD * b * d * d / 6 * KZ
    V = max(0.0, max(abs(f[1]), abs(f[7])) - w * d)      # 7.5.7.2.1: loads within d of the support omitted
    Vr = 0.9 * GR['24f-E']['fv'] * KD * 2 * b * d / 3
    return max(M / Mr, V / Vr)


def dowel_conn(Pf, b, d, KD):
    """single central knife plate 12.7 mm 350W, 3/4 in A307 dowels in double shear (O86 12.4); returns dict or None"""
    dF, tp = 19.05, 12.7; G = 0.49
    t1 = (b - tp - 2.0) / 2.0
    f1 = 50 * G * (1 - 0.01 * dF) * KD                # wood, parallel to grain (12.4.4.3.3.1), K_SF = K_T = 1
    f2 = 3.0 * (0.8 / 0.8) * 450.0                     # steel plate (12.4.4.3.3.2)
    My = dF ** 3 * 310.0 / 6                           # A307 (12.4.4.3.3.3)
    a_ = f1 * dF * t1; c_ = 0.5 * f2 * dF * tp
    r = math.sqrt(f1 * f2 * dF / (f1 + f2) * My)
    d_ = r + f1 * dF * t1 / 5; g_ = 2 * r
    nu = min(a_, c_, d_, g_)
    SQ = 3 * dF; eP = max(1.5 * dF, SQ / 2); SP = 4 * dF; aL = 7 * dF
    nRmax = int((d - 2 * eP) // SQ) + 1
    fv, ftn = GR['16c-E']['fv'] * KD, GR['16c-E']['ftn'] * KD
    best = None
    for nR in range(1, nRmax + 1):
        hp = (nR - 1) * SQ + 2 * eP                                    # knife-plate height
        An = b * d - (tp + 2.0) * hp - nR * (dF + 1.6) * (b - tp - 2.0)
        if An < 0.75 * b * d: break                                    # 12.4.4.6.2: <= 25 % removed
        for nc in range(2, 13):
            nF = nR * nc
            Nr = 0.8 * nu * 2 * nF
            PRij = 1.2 * fv * 0.65 * t1 * nc * min(aL, SP)               # side member, K_LS 0.65
            PRr = 2 * 0.7 * PRij * nR
            A_pg = t1 * max(0.0, (nR - 1) * (SQ - dF - 1.6))
            PGr = 2 * 0.7 * (PRij + ftn * A_pg) if nR > 1 else PRr
            TNr = 0.9 * ftn * An
            Pr = min(PRr, PGr, TNr)
            if Pf <= Nr and Pf <= Pr:
                c = dict(nR=nR, nc=nc, n=nF, Nr=round(Nr / 1e3), Pr=round(Pr / 1e3), gov='yield' if Nr <= Pr else 'brittle',
                         mode=min((a_, 'a'), (c_, 'c'), (d_, 'd'), (g_, 'g'))[1], ductile=Nr <= Pr)
                if best is None or nF < best['n']: best = c
                break
    return best
    return None


# ---------------------------------------------------------------- design loop
def llr(B):    # NBC 2020 4.1.5.9: B = tributary area, m2; (1) office-type loads < 4.8 kPa, (2) loads >= 4.8 kPa / storage
    if LD['L'] >= 4.8e-3 - 1e-9:
        return 1.0 if B <= 80 else min(1.0, 0.5 + math.sqrt(20.0 / B))
    return 1.0 if B <= 20 else min(1.0, 0.3 + math.sqrt(9.8 / B))


def design(lay, maxit=25, verbose=True):
    sec = dict(col={(c, t): COLS[2] for c in ('int', 'edge', 'cor', 'br') for t in range(4)},
               gx={t: (215, 608) for t in range(4)}, gy=(175, 304), gb={t: (215, 608) for t in range(4)},
               br={(a, t): COLS[4] for a in ('X', 'Y') for t in range(4)})
    if lay in ('R', 'RO'):                    # C3-line diagonals in their own group, starting at the smallest section
        sec['br'].update({('C', t): COLS[0] for t in range(4)})
    sec['wt'] = WALL['t0']
    if LATMAT == 'steel':
        h_ = hss_list(); sec['br'] = {k_: h_[0] for k_ in sec['br']}
        sec['scol'] = {t: wcol_list()[0] for t in range(4)}
    for it in range(maxit):
        M = build(sec, lay, mass=True)
        lam = ops.eigen(3)
        Ts = [2 * math.pi / math.sqrt(abs(l)) for l in lam]
        if os.environ.get("DBG"): print("lam", lam, flush=True)
        # identify X / Y modes by master displacement
        T = {}
        for m in range(3):
            ux = abs(ops.nodeEigenvector(M.masters[N], m + 1, 1)); uy = abs(ops.nodeEigenvector(M.masters[N], m + 1, 2))
            d_ = 'X' if ux > uy else 'Y'
            if d_ not in T: T[d_] = Ts[m]
        T.setdefault('X', Ts[0]); T.setdefault('Y', Ts[0])
        ops.wipeAnalysis()
        W = dyn_wind(T)
        R = {}
        for c in ('D', 'L', 'S'):
            R[c] = run_case(M, c)
        for ax in ('X', 'Y'):
            Fw_ = wind_forces(W[ax]['Cg'], ax, W[ax]['proc'])
            R['W' + ax] = run_case(M, 'W', Fw_, ax)
            Bw_ = PL                    # NBC 4.1.7.3: cases B/D eccentricity 0.15 x width
            R['TW' + ax] = run_case(M, 'T', {k: F * 0.15 * Bw_ for k, F in Fw_.items()})
        # seismic, NBC 2020 4.1.8.11 ESFP (timber braced frame with ductile connections, Type LD: Rd = Ro = 1.5)
        SA = {0.2: 0.054, 0.5: 0.032, 1.0: 0.017, 2.0: 0.0078, 5.0: 0.0021, 10.0: 0.0007}       # Winnipeg, site class C
        def Sof(Tq):
            ks = sorted(SA)
            if Tq <= ks[0]: return SA[ks[0]]
            for a_, b_ in zip(ks, ks[1:]):
                if Tq <= b_: return SA[a_] + (SA[b_] - SA[a_]) * (Tq - a_) / (b_ - a_)
            return SA[ks[-1]]
        hn = Z(N) / 1000.0; Ta = (0.05 * hn ** 0.75 if LATMAT == 'concrete' else 0.025 * hn); RdRo = 1.5 * 1.3 if LATMAT in ('steel', 'concrete') else 1.5 * 1.5   # steel CBF Type CC (S16 27.11): Rd 1.5, Ro 1.3
        wk = {k: ((LD['Droof'] + 0.25 * LD['S']) if k == N else (LD['D'] + (0.6 * LD['L'] if LD['L'] >= 4.8e-3 - 1e-9 else 0.0))) * PL * PL + M.wallW[k] for k in range(1, N + 1)}   # NBC 4.1.8.2: 60 % of storage load
        Wt = sum(wk.values()); SEIS = {}
        for ax in ('X', 'Y'):
            Td = min(T[ax], 2.0 * Ta)
            V = max(Sof(Td), Sof(2.0)) * Wt / RdRo; V = min(V, 2.0 / 3.0 * SA[0.2] * Wt / RdRo)
            sw = sum(wk[k] * Z(k) for k in wk); Fe = {k: V * wk[k] * Z(k) / sw for k in wk}
            R['E' + ax] = run_case(M, 'W', Fe, ax)
            Dn = PL
            R['TE' + ax] = run_case(M, 'T', {k: F * 0.10 * Dn for k, F in Fe.items()})
            dd = R['E' + ax][1]; ix = 0 if ax == 'X' else 1
            dmax = max(abs(dd[k][ix] - (dd[k - 1][ix] if k > 1 else 0)) / Hk(k) for k in dd) * RdRo
            SEIS[ax] = dict(T=round(Td, 3), V_kN=round(V / 1e3, 1), V_W=round(V / Wt, 4), drift=round(dmax, 5))
        # SLS drift (q10 ~ 0.75 q50)
        dr = {}
        for ax, ix in (('X', 0), ('Y', 1)):
            dd = R['W' + ax][1]; dr[ax] = max(abs(dd[k][ix] - (dd[k - 1][ix] if k > 1 else 0)) / Hk(k) for k in dd) * 0.75
        # U2 (wind): storey-based amplification
        Wtot = sum((LD['Droof'] if k == N else LD['D']) * PL * PL for k in range(1, N + 1))
        U2 = {}
        for ax, ix in (('X', 0), ('Y', 1)):
            Fw = wind_forces(W[ax]['Cg'], ax, W[ax]['proc']); dd = R['W' + ax][1]
            u = 1.0
            for k in range(1, N + 1):
                Vk = sum(Fw[kk] for kk in range(k, N + 1)); Pk = 1.25 * Wtot * (N - k + 1) / N
                Dk = abs(dd[k][ix] - (dd[k - 1][ix] if k > 1 else 0)) * 1.4
                u = max(u, 1.0 / max(0.2, 1 - Pk * Dk / (1.4 * Vk * Hk(k))))
            U2[ax] = u
        combos = [('C1 1.4D', dict(D=1.4), None), ('C2 1.25D+1.5L+1.0S', dict(D=1.25, L=1.5, S=1.0), 'std'),   # NBC 2020 Table 4.1.3.2.-A
                  ('C3 1.25D+1.5S+1.0L', dict(D=1.25, S=1.5, L=1.0), 'std')]
        # NBC 2020 4.1.7.3 wind load cases A (full), B (75 % + e = 0.15 B), C (75 % both ways), D (75 % of C + e)
        WL = []
        for ax in ('X', 'Y'):
            for sg in (1, -1):
                u = U2[ax]
                WL.append((f'A {"+" if sg > 0 else "-"}{ax}', {'W' + ax: sg * u}))
                for st in (1, -1):
                    WL.append((f'B {"+" if sg > 0 else "-"}{ax}{"+e" if st > 0 else "-e"}', {'W' + ax: 0.75 * sg * u, 'TW' + ax: 0.75 * st * u}))
        for sx in (1, -1):
            for sy in (1, -1):
                WL.append((f'C {sx:+d}X{sy:+d}Y', {'WX': 0.75 * sx * U2['X'], 'WY': 0.75 * sy * U2['Y']}))
                for st in (1, -1):
                    WL.append((f'D {sx:+d}X{sy:+d}Y{"+e" if st > 0 else "-e"}', {'WX': 0.5625 * sx * U2['X'], 'WY': 0.5625 * sy * U2['Y'],
                                                                             'TWX': 0.5625 * st * U2['X'], 'TWY': 0.5625 * st * U2['Y']}))
        for wn, wf in WL:
            w14 = {k: 1.4 * v for k, v in wf.items()}; w04 = {k: 0.4 * v for k, v in wf.items()}
            combos += [(f'C4 1.25D+1.4W+0.5L {wn}', dict(D=1.25, L=0.5, **w14), 'short'),
                       (f'C4s 1.25D+1.4W+0.5S {wn}', dict(D=1.25, S=0.5, **w14), 'short'),
                       (f'C5 0.9D+1.4W {wn}', dict(D=0.9, **w14), 'short'),
                       (f'C2w 1.25D+1.5L+0.4W {wn}', dict(D=1.25, L=1.5, **w04), 'std'),
                       (f'C3w 1.25D+1.5S+0.4W {wn}', dict(D=1.25, S=1.5, **w04), 'std')]
        for ax in ('X', 'Y'):                           # 1.0D + 1.0E + 0.5L + 0.25S, accidental torsion +/-0.10 Dn
            for sg in (1, -1):
                for st in (1, -1):
                    combos.append((f'C6 1.0D+1.0E+0.5L+0.25S {"+" if sg > 0 else "-"}{ax}{"+t" if st > 0 else "-t"}',
                                   dict(D=1.0, L=0.5, S=0.25, **{'E' + ax: sg * U2[ax], 'TE' + ax: st * U2[ax]}), 'short'))
        res = {}; ratio = {}
        for t, e in M.el.items():
            worst = (0.0, '')
            for name, fac, dur in combos:
                f = [0.0] * len(R['D'][0][t])
                for c, a in fac.items():
                    sc = a
                    if c == 'L' and e['kind'] in ('col', 'spec'):
                        sc = a * llr(trib1(e['i']) * trib1(e['j']) / 1e6 * (N - e['k'] + 1))
                    f = [x + sc * y for x, y in zip(f, R[c][0][t])]
                if dur is None: KD = 0.65
                elif dur == 'short': KD = 1.15
                else:
                    fd = abs(R['D'][0][t][0]); fl = abs(R['L'][0][t][0]) + abs(R['S'][0][t][0])
                    KD = KD_perm(fd, fl)
                if e['kind'] == 'link':
                    r = 0.0
                elif e['kind'] == 'wall':
                    r = wall_check(e, f, sec)
                elif e['kind'] == 'spec':
                    r = col_check(e, f, KD, SPEC['fc'], SPEC['E'])
                elif e['kind'] == 'col' and e.get('mat') == 'steel':
                    s_ = steel_sec()[e['sn']]; Pc = max(0.0, f[0]); T_ = max(0.0, -f[0])
                    Cr = s16_Cr(s_['A'], s_['ry'], e['L'], n=1.34)
                    Mrx = 0.9 * s_['Zx'] * 350.0; Mry = 0.9 * s_['Zy'] * 350.0
                    Mx = max(abs(f[5]), abs(f[11])); My = max(abs(f[4]), abs(f[10]))
                    r = (Pc / Cr if Pc > 0 else T_ / (0.9 * s_['A'] * 350.0)) + 0.85 * Mx / Mrx + 0.6 * My / Mry   # S16 13.8.2 (conservative)
                elif e['kind'] == 'col':
                    r = col_check(e, f, KD, GR['16c-E']['fc'], GR['16c-E']['E'])
                elif e['kind'] == 'beam' and e.get('mat') == 'steel':
                    wf = sum(fac.get(c, 0) * e['w'][c] for c in ('D', 'L', 'S')); r = steel_beam_check(e, f, wf)
                elif e['kind'] == 'beam':
                    e['wf'] = sum(fac.get(c, 0) * e['w'][c] for c in ('D', 'L', 'S'))
                    if e['grp'] == 'gb':
                        # chevron beams: designed for gravity as if the braces were absent (S16 27.6 practice for
                        # LD chevrons; avoids the stiff-beam/brace-truss load attraction loop), span = 2 half-beams
                        Ls = 2 * e['L']; wf = e['wf']
                        fs = [0.0, wf * Ls / 2, 0, 0, 0, 0, 0, wf * Ls / 2, 0, 0, 0, 0]
                        r = beam_check(dict(e, L=Ls), fs, KD)
                    else:
                        r = beam_check(e, f, KD)
                elif e.get('mat') == 'steel':          # HSS brace, S16-24 13.3 (n = 1.34, K = 1.0) and 13.2 gross yielding
                    s_ = steel_sec()[e['sn']]; Pf = f[0]
                    if Pf < 0:
                        r = -Pf / s16_Cr(s_['A'], s_['r'], e['L']) if e['L'] / s_['r'] <= 200 else 9.9
                    else:
                        r = Pf / (0.9 * s_['A'] * 350.0)
                    e.setdefault('Pmax', 0.0); e['Pmax'] = max(e['Pmax'], abs(Pf))
                else:
                    Pf = f[0]
                    if Pf < 0:
                        Pr, Cc = comp_res(e['b'], e['d'], e['L'], GR['16c-E']['fc'], GR['16c-E']['E'], KD)
                        r = -Pf / Pr if Cc <= 50 else 9.9
                    else:
                        r = Pf / (0.9 * GR['16c-E']['ftg'] * KD * e['b'] * e['d'])
                    e.setdefault('Pmax', 0.0); e['Pmax'] = max(e['Pmax'], abs(Pf))
                if r > worst[0]: worst = (r, name)
            ratio[t] = worst
        # brace connections
        conn = {}
        for t, e in M.el.items():
            if e['kind'] == 'brace':
                key = e.get('bkey', (e['ax'], tier(e['k'])))
                conn[key] = max(conn.get(key, 0.0), e.get('Pmax', 0.0))
        conn_ok = {key: dowel_conn(P, *sec['br'][key], 1.15) for key, P in conn.items()} if LATMAT != 'steel' else {}
        # resize
        changes = set()
        for t, e in M.el.items():
            r = ratio[t][0]
            if e['kind'] == 'col' and r > 1.0:
                changes.add(('col', (e['cl'] if e['cl'] != 'spec' else 'int', tier(e['k']))))
            elif e['kind'] == 'beam' and e.get('grp') == 'tb' and r > 1.0:
                changes.add(('tb', 0))
            elif e['kind'] == 'beam' and r > 1.0:
                changes.add(('gx', tier(e['k'])) if e['grp'] == 'gx' else (('gb', tier(e['k'])) if e['grp'] == 'gb' else ('gy', 0)))
            elif e['kind'] == 'brace' and r > 1.0:
                changes.add(('br', e.get('bkey', (e['ax'], tier(e['k'])))))
            elif e['kind'] == 'wall' and r > 1.0:
                changes.add(('wall', 0))
        for key, c in conn_ok.items():
            if c is None: changes.add(('br', key))
        for ax in ('X', 'Y'):
            if dr[ax] > 1 / 500 and LATMAT == 'concrete': changes.add(('wall', 0))
            elif dr[ax] > 1 / 500:                 # drift: stiffer braces and braced-bay columns (overturning shortening)
                for t in range(4): changes.add(('br', (ax, t))); changes.add(('col', ('br', t)))
        spec = [ratio[t] for t, e in M.el.items() if e['kind'] == 'spec'][0]
        if verbose:
            print(lay, 'it', it, 'T', {k: round(v, 2) for k, v in T.items()}, 'Cg', {k: W[k]['Cg'] for k in W}, 'drift', {k: f'h/{1 / v:.0f}' for k, v in dr.items()},
                  'C3', round(spec[0], 3), spec[1], 'changes', sorted(map(str, changes))[:8], flush=True)
        if not changes: break
        STEP = 3 if max(dr.values()) > 1.3 / 500 else 1      # steel: climb the dense HSS / W lists faster while drift is far off
        for kind, key in changes:
            if kind == 'wall':
                sec['wt'] += 50
            elif kind == 'tb':
                global TBEAM
                L_ = sorted([n for n in steel_sec() if n.startswith('W') and 'Ix' in steel_sec()[n]], key=lambda n: steel_sec()[n]['Ix'])
                TBEAM = L_[L_.index(TBEAM) + 1]
            elif kind == 'col' and LATMAT == 'steel' and key[0] == 'br':
                L_ = wcol_list(); cur = L_.index(sec['scol'][key[1]]); sec['scol'][key[1]] = L_[min(cur + STEP, len(L_) - 1)]
            elif kind == 'col':
                cur = COLS.index(sec['col'][key]); sec['col'][key] = COLS[min(cur + 1, len(COLS) - 1)]
            elif kind == 'gx':
                cur = BEAMS.index(sec['gx'][key]); sec['gx'][key] = BEAMS[min(cur + 1, len(BEAMS) - 1)]
            elif kind == 'gb':
                cur = BEAMS.index(sec['gb'][key]); sec['gb'][key] = BEAMS[min(cur + 1, len(BEAMS) - 1)]
            elif kind == 'gy':
                cur = BEAMS.index(sec['gy']); sec['gy'] = BEAMS[min(cur + 1, len(BEAMS) - 1)]
            elif LATMAT == 'steel':
                L_ = hss_list(); cur = L_.index(sec['br'][key]); sec['br'][key] = L_[min(cur + STEP, len(L_) - 1)]
            else:
                cur = COLS.index(sec['br'][key]); sec['br'][key] = COLS[min(cur + 1, len(COLS) - 1)]
    # fire-interface quantities
    tC3 = [t for t, e in M.el.items() if e['kind'] == 'spec'][0]
    P0 = (R['D'][0][tC3][0] + 0.25 * R['L'][0][tC3][0] + 0.25 * R['S'][0][tC3][0]) / 1e3
    Pgrav = (1.25 * R['D'][0][tC3][0] + 1.5 * R['L'][0][tC3][0] * llr(trib1(C3[0]) * trib1(C3[1]) / 1e6 * N) + 1.0 * R['S'][0][tC3][0]) / 1e3
    Mk = build(sec, lay, with_c3=False)
    _, _, uz = run_case(Mk, 'unit'); K = 1000.0 / abs(uz) / 1000.0           # kN/mm
    ops.wipe()
    A = SPEC['b'] * SPEC['d']; Kps = SPEC['E'] * A / H1 / 1000.0
    Pr_g, _ = comp_res(SPEC['b'], SPEC['d'], H1, SPEC['fc'], SPEC['E'], 1.0)
    Cu, _ = comp_res(SPEC['b'], SPEC['d'], H1, SPEC['fc'], SPEC['E'], 1.0, phi=1.0)
    # storey-by-storey summary and the diaphragm transfer where the C3-line diagonals start
    c3l = lambda e: e['kind'] == 'brace' and e['ln'] == C3[1] and e['ax'] == 'X' and e['bay'] in (C3[0] - 1, C3[0])
    storeys = {}
    for k in range(1, N + 1):
        el_k = [(t, e) for t, e in M.el.items() if e['k'] == k]
        storeys[k] = dict(perimeter_braces=round(max([ratio[t][0] for t, e in el_k if e['kind'] == 'brace' and not c3l(e)] or [0]), 3),
                          c3_line_braces=round(max([ratio[t][0] for t, e in el_k if c3l(e)] or [0]), 3),
                          columns=round(max([ratio[t][0] for t, e in el_k if e['kind'] == 'col'] or [0]), 3),
                          beams=round(max([ratio[t][0] for t, e in el_k if e['kind'] == 'beam'] or [0]), 3),
                          governing_brace=max([(ratio[t][0], ratio[t][1]) for t, e in el_k if e['kind'] == 'brace'] or [(0, '')])[1])
    kmin = min([e['k'] for e in M.el.values() if c3l(e)] or [0])
    transfer = None
    if kmin > 1:
        Fh = sum(e.get('Pmax', 0.0) * (math.sqrt(max(0.0, e['L'] ** 2 - Hk(kmin) ** 2)) / e['L']) for e in M.el.values() if c3l(e) and e['k'] == kmin)
        depth = PL
        transfer = dict(level=kmin - 1, F_kN=round(Fh / 1e3, 1), shear_flow_kN_per_m=round(Fh / 2 / depth, 2),
                        note='horizontal force of the lowest C3-line diagonals (factored envelope), carried by the floor diaphragm to the two perimeter braced lines; shear flow = F / 2 / plan depth')
    out = dict(layout=lay, converged=not changes, seismic=SEIS, storey_check=storeys, transfer=transfer, T=T, wind=W, U2=U2, drift={k: round(1 / v) for k, v in dr.items()},
               C3=dict(ratio=round(spec[0], 3), gov=spec[1], grav=round(Pgrav * 1e3 / Pr_g, 3), P0=round(P0, 1),
                       P0_Cu=round(P0 * 1e3 / Cu, 3), Cu=round(Cu / 1e3), Pr=round(Pr_g / 1e3)),
               K=round(K, 2), Kps=round(Kps, 1), beta=round(K / Kps, 3),
               sections=dict(col={f'{c}{t}': f'{b}x{d}' for (c, t), (b, d) in sec['col'].items()},
                             gx={t: f'{b}x{d}' for t, (b, d) in sec['gx'].items()}, gb={t: f'{b}x{d}' for t, (b, d) in sec['gb'].items()}, gy='%dx%d' % sec['gy'],
                             br={f'{a}{t}': (v if isinstance(v, str) else f'{v[0]}x{v[1]}') for (a, t), v in sec['br'].items()},
                             scol={t: v for t, v in sec.get('scol', {}).items()}, wall_t=sec.get('wt')),
               beam_groups={g: round(max([ratio[t][0] for t, e in M.el.items() if e['kind'] == 'beam' and e['grp'] == g] or [0]), 3) for g in ('gx', 'gy', 'gb', 'tb')},
               beam_gov={g: max([ratio[t] for t, e in M.el.items() if e['kind'] == 'beam' and e['grp'] == g] or [(0, '')])[1] for g in ('gx', 'gy', 'gb', 'tb')},
               transfer_beam=TBEAM, walls=wall_summary(M, ratio, sec) if LATMAT == 'concrete' else None,
               connections={f'{a}{t}': c for (a, t), c in conn_ok.items()},
               brace_force={f'{a}{t}': round(P / 1e3) for (a, t), P in conn.items()})
    return out


CASES = {  # key: (bays, bay mm, storeys, layout)
    'TA4_P': (4, 6000.0, 4, 'P'), 'TA4_C': (4, 6000.0, 4, 'C'),
    'TA5_P': (4, 6000.0, 5, 'P'),
    'TA4_C2': (4, 6000.0, 4, 'C2'), 'TA4_D2_G75': (4, 7500.0, 4, 'D2'), 'TA4_D2_G68': (4, 6800.0, 4, 'D2'), 'TA4_D2_G66': (4, 6600.0, 4, 'D2'), 'TA4_D3_G66': (4, 6600.0, 4, 'D3'), 'TA4_D3_G64': (4, 6400.0, 4, 'D3'), 'TA4_D3_G65': (4, 6500.0, 4, 'D3'), 'TA4_D3_G645': (4, 6450.0, 4, 'D3'), 'TA4_D2_G72': (4, 7200.0, 4, 'D2'), 'TA4_D2_G78': (4, 7800.0, 4, 'D2'), 'TA4_D': (4, 6000.0, 4, 'D'), 'TA4_D2': (4, 6000.0, 4, 'D2'),
    'TA4_P_G64': (4, 6400.0, 4, 'P'), 'TA4_C_G70': (4, 7000.0, 4, 'C'), 'TA4_P_G62': (4, 6200.0, 4, 'P'), 'TA4_C_G73': (4, 7300.0, 4, 'C'), 'TA4_C_G71': (4, 7100.0, 4, 'C'),     # gravity-governed, C3 about 100 %
}


if __name__ == '__main__':
    for key in sys.argv[1:]:
        h_ = 3500.0; bays_ = None
        if key in CASES:
            nx, s_, n, lay = CASES[key][:4]; h_ = CASES[key][4] if len(CASES[key]) > 4 else 3500.0
        elif re.match(r'^T[SC]\d+(L48)?_', key):   # timber gravity frame + STEEL braces (TS) or CONCRETE walls (TC):
            # T<S|C><storeys>[L48]_<layout>[-<W beam>]_<bay mm>, 4 x 4 bays x 3.5 m; L48 = 4.8 kPa floor live load (storage / assembly)
            parts = key.split('_'); pfx, lay = parts[:2]; m_ = re.match(r'^T([SC])(\d+)(L48)?$', pfx)
            LATMAT = 'steel' if m_.group(1) == 'S' else 'concrete'; n = int(m_.group(2))
            if len(parts) == 4:            # unequal bays: ..._<inner mm beside C3>_<outer mm>, 6 x 6 bays (outer, outer, inner, inner, outer, outer)
                a_, o_ = float(parts[2]), float(parts[3]); nx = 6; bays_ = [o_, o_, a_, a_, o_, o_]; s_ = a_
                h_ = {11: 3810.0, 12: 3470.0}.get(n, 3500.0)   # first storey 3.81 m always; above: 11 x 3.81 = 41.9 m (Masoud T2), 12: 3.81 + 11 x 3.47 = 41.98 m (EMTC 42 m), 6: 3.5 m
            else:
                nx, s_ = 4, float(parts[2])
            if m_.group(3): LD['L'] = 4.8e-3
            if '-' in lay: lay, TBEAM = lay.split('-')
        elif key.startswith('T2V_') or key.startswith('TAV_'):   # unequal bays: <pfx>_<layout>_<inner mm>_<outer mm>
            pfx, lay, a_, o_ = key.split('_'); a_, o_ = float(a_), float(o_)
            nx = 6; bays_ = [o_, o_, a_, a_, o_, o_]; s_ = a_
            n, h_ = (11, 3810.0) if pfx == 'T2V' else (4, 3500.0)
        elif key.startswith('T2R_'):            # T2 redesign: T2R_<layout>_<bay mm> -> 11 storeys x 3.81 m (Masoud's T2), 8 x 8 bays
            _, lay, s_ = key.split('_'); nx, n, s_, h_ = 8, 11, float(s_), 3810.0
        else:                              # e.g. TB8_3200_P = 12 storeys, 8 x 8 bays of 3200 mm, layout P
            p, s_, lay = key.split('_')[:3]; nx, n, s_ = int(p[2:] or 4), 12, float(s_); h_ = 3470.0   # 3.81 + 11 x 3.47 = 41.98 m (EMTC 42 m)
        configure(nx, s_, n, h_, bays_)
        r = design(lay, maxit=int(__import__("os").environ.get("MAXIT", 30))); r.update(key=key, bays=nx, bay=s_, bay_list=BAYS, storeys=n, storey_h=H, first_storey_h=H1, height_m=round(Z(n) / 1000.0, 2), live_kPa=LD["L"] * 1e3)
        json.dump(r, open(f'out/timber_{key}.json', 'w'), indent=1, default=str)
        print(key, json.dumps({k: r[k] for k in ('converged', 'K', 'beta', 'C3', 'drift')}, default=str), flush=True)
