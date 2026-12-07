"""HFP reference buildings: OpenSeesPy 3D linear models (units N, mm, MPa).

Buildings
  S01  braced steel, composite deck (composite beam I, see COMP_I), 12 storeys, 4x4 bays of 6 m (tests S0, S1)
  S2   steel moment frame, 6 storeys (user's OpenSees reference building)
  T01  glulam girders + 5-ply CLT + 60 mm topping, 4 storeys (tests T0, T1)
  T2   point-supported 7-ply CLT on 3 x 4 m grid, 12 storeys (M 2026-12-04: C3 eta about 1.0)

build(key, N=None, removed=False, conn=None) builds the model in OpenSees and
returns a registry (nodes, elements, C3 tags) used by analyses and exporters.
"""
import math
import openseespy.opensees as ops

E_S, G_S = 200000.0, 77000.0
E_GL, G_GL = 10300.0, 10300.0 / 16
H = 3810.0

SEC = {  # A, Ix(strong), Iy(weak), J, Zx, Zy, rx, ry
    'W310x97':  dict(A=12300, Ix=222e6, Iy=72.4e6, J=0.91e6, Zx=1590e3, Zy=723e3, Sx=1440e3, rx=134, ry=76.9, E=E_S, G=G_S),
    'W310x118': dict(A=15000, Ix=275e6, Iy=90.2e6, J=1.60e6, Zx=1950e3, Zy=891e3, Sx=1760e3, rx=135, ry=77.5, E=E_S, G=G_S),
    'W310x67':  dict(A=8530, Ix=145e6, Iy=20.7e6, J=0.53e6, Zx=1060e3, Zy=310e3, Sx=949e3, rx=130, ry=49.3, E=E_S, G=G_S),
    'W250x49':  dict(A=6250, Ix=70.6e6, Iy=15.1e6, J=0.23e6, Zx=606e3, Zy=228e3, Sx=544e3, rx=106, ry=49.2, E=E_S, G=G_S),
    'W410x46':  dict(A=5890, Ix=156e6, Iy=5.14e6, J=0.19e6, Zx=885e3, Zy=108e3, Sx=773e3, rx=163, ry=29.5, E=E_S, G=G_S),
    'W410x60':  dict(A=7600, Ix=216e6, Iy=12.0e6, J=0.33e6, Zx=1190e3, Zy=208e3, Sx=1060e3, rx=169, ry=39.9, E=E_S, G=G_S),
    'W310x33':  dict(A=4180, Ix=65.0e6, Iy=1.92e6, J=0.09e6, Zx=480e3, Zy=47e3, Sx=415e3, rx=125, ry=21.5, E=E_S, G=G_S),
    'HSS203x203x9.5': dict(A=6970, r=79.0, E=E_S),
    'HSS178x178x8.0': dict(A=5160, r=69.0, E=E_S),
    'HSS152x152x8.0': dict(A=4310, r=58.6, E=E_S),
    'HSS127x127x6.4': dict(A=2960, r=48.9, E=E_S),
    # deeper girders for the capacity-designed chevron beams (S1E), bare steel
    'W460x74':  dict(A=9450, Ix=333e6, Iy=16.6e6, J=0.52e6, Zx=1660e3, Zy=259e3, Sx=1460e3, rx=188, ry=41.9, E=E_S, G=G_S),
    'W530x101': dict(A=12900, Ix=617e6, Iy=26.9e6, J=1.08e6, Zx=2610e3, Zy=399e3, Sx=2300e3, rx=219, ry=45.7, E=E_S, G=G_S),
    'W610x125': dict(A=15900, Ix=985e6, Iy=39.3e6, J=1.73e6, Zx=3680e3, Zy=554e3, Sx=3220e3, rx=249, ry=49.7, E=E_S, G=G_S),
    'W690x170': dict(A=21600, Ix=1700e6, Iy=66.8e6, J=3.79e6, Zx=5640e3, Zy=850e3, Sx=4900e3, rx=281, ry=55.6, E=E_S, G=G_S),
    'W760x196': dict(A=25100, Ix=2400e6, Iy=81.6e6, J=5.0e6, Zx=7110e3, Zy=1040e3, Sx=6230e3, rx=309, ry=57.0, E=E_S, G=G_S),
    'W840x226': dict(A=28900, Ix=3400e6, Iy=90.3e6, J=6.9e6, Zx=8870e3, Zy=1150e3, Sx=7790e3, rx=343, ry=55.9, E=E_S, G=G_S),
    'W920x289': dict(A=36800, Ix=5050e6, Iy=156e6, J=11.6e6, Zx=12400e3, Zy=1900e3, Sx=10900e3, rx=371, ry=65.1, E=E_S, G=G_S),
    # heavier columns for braced lines (capacity design), CISC handbook values rounded
    'W310x143': dict(A=18200, Ix=347e6, Iy=112e6, J=3.11e6, Zx=2410e3, Zy=1110e3, Sx=2150e3, rx=138, ry=78.6, E=E_S, G=G_S),
    'W310x179': dict(A=22800, Ix=445e6, Iy=144e6, J=5.95e6, Zx=3050e3, Zy=1420e3, Sx=2680e3, rx=140, ry=79.5, E=E_S, G=G_S),
    'W310x226': dict(A=28900, Ix=596e6, Iy=189e6, J=11.4e6, Zx=3970e3, Zy=1840e3, Sx=3420e3, rx=144, ry=80.8, E=E_S, G=G_S),
    'W310x253': dict(A=32200, Ix=682e6, Iy=215e6, J=15.9e6, Zx=4600e3, Zy=2100e3, Sx=3870e3, rx=146, ry=81.8, E=E_S, G=G_S),
    'W310x283': dict(A=36000, Ix=789e6, Iy=246e6, J=22.0e6, Zx=5240e3, Zy=2400e3, Sx=4360e3, rx=148, ry=82.6, E=E_S, G=G_S),
    # link / EBF beam candidates
    'W410x85':  dict(A=10800, Ix=315e6, Iy=18.0e6, J=0.93e6, Zx=1730e3, Zy=278e3, Sx=1510e3, rx=171, ry=40.8, E=E_S, G=G_S),
    'W460x106': dict(A=13500, Ix=488e6, Iy=25.1e6, J=1.46e6, Zx=2390e3, Zy=390e3, Sx=2080e3, rx=190, ry=43.1, E=E_S, G=G_S),
    'W530x138': dict(A=17600, Ix=861e6, Iy=38.7e6, J=2.5e6, Zx=3610e3, Zy=592e3, Sx=3140e3, rx=221, ry=46.9, E=E_S, G=G_S),
    'GL297x298': dict(A=297*298, Ix=297*298**3/12, Iy=298*297**3/12, J=0.141*298*297**3, b=297, d=298, E=E_GL, G=G_GL),
    'GL265x570': dict(A=265*570, Ix=265*570**3/12, Iy=570*265**3/12, J=0.25*570*265**3, b=265, d=570, E=E_GL, G=G_GL),
    # CLT strips: EI per metre width from layer stack (longitudinal layers only)
    'CLT175x6000': dict(A=175*6000*0.6, Ix=3.54e8*6, Iy=1e12, J=1e9, E=11700.0, G=500.0, w=6000, Mr_per_m=87e6),
    'CLT245maj3000': dict(A=245*3000*0.57, Ix=8.72e8*3, Iy=1e12, J=1e9, E=11700.0, G=500.0, w=3000, Mr_per_m=154e6),
    'CLT245min4000': dict(A=245*4000*0.43, Ix=3.54e8*4, Iy=1e12, J=1e9, E=9000.0, G=500.0, w=4000, Mr_per_m=40e6),
    'WALL_EQ': dict(A=20000.0, r=1e9, E=E_S),
    # 12-storey T2 (M 2026-12-04): CLT shear walls, 7-ply 245 mm. In-plane shear stiffness of panel + connections as equivalent
    # steel diagonals (area per storey third; assumed, drift is far below h/500 and C3's load and K_NS do not depend on it); the wall's vertical stiffness as
    # 'wallv' strips at each wall-line node: 3 longitudinal layers (105 mm) x 3000 mm tributary width, E0 = 11700 MPa.
    'WALL_T2_0': dict(A=6000.0, r=1e9, E=E_S), 'WALL_T2_1': dict(A=4500.0, r=1e9, E=E_S), 'WALL_T2_2': dict(A=3000.0, r=1e9, E=E_S),
    'CLTW_V': dict(A=105 * 3000.0, Ix=105 * 3000.0 ** 3 / 12, Iy=3000 * 105.0 ** 3 / 12, J=1e9, E=11700.0, G=500.0),
}

# ---- composite floors (steel buildings) ----
# 76 mm deck + 65 mm cover (140 mm slab), f'c 25 MPa, Ec = 4500*sqrt(f'c) = 22.5 GPa, n = 8.9.
# Transformed I with b_e = min(L/4, spacing), concrete above the ribs only; S16 cl. 17.3.2 effective
# I_e = I_s + 0.85 (I_t - I_s) (full shear connection).  Braced building beams: positive moment -> I_e.
# Moment-frame girders: hogging at the columns -> I = 0.6 I_e + 0.4 I_s (AISC 360 Comm. I3 practice).
# Flexural strength checks still use the bare steel section (conservative).
# Extra W shapes for S2E_R (CISC Handbook properties, data/cisc_shapes.json), added only where SEC lacks them
def _add_cisc(names):
    import json as _j, os as _o
    f = _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), 'data', 'cisc_shapes.json')
    if not _o.path.exists(f): return
    d = _j.load(open(f))
    for n in names:
        if n not in SEC and n in d:
            SEC[n] = dict({k: d[n][k] for k in ('A', 'Ix', 'Iy', 'J', 'Zx', 'Zy', 'Sx', 'rx', 'ry', 'd', 'w', 'b', 't')}, E=200000.0, G=77000.0)


_add_cisc(['W310x313', 'W310x500', 'W310x454', 'W310x415', 'W360x79', 'W360x45'])
COMPOSITE = True
COMP_I = {('braced', 'W410x46'): 3.03, ('braced', 'W310x33'): 3.83,
          ('mf', 'W410x60'): 2.04, ('mf', 'W310x33'): 3.83}


def comp_factor_mf(sec):
    """I factor of a composite moment-frame girder (same rules as COMP_I: b_e = 1500 mm, 65 mm slab above the ribs,
    n = 8.9, I_e = I_s + 0.85 (I_t - I_s), I = 0.6 I_e + 0.4 I_s)"""
    s = SEC[sec]; d = s['d']; Ac = 1500 * 65 / 8.9; yc = d + 76 + 32.5; ys = d / 2
    yb = (s['A'] * ys + Ac * yc) / (s['A'] + Ac)
    It = s['Ix'] + s['A'] * (yb - ys) ** 2 + 1500 * 65 ** 3 / 12 / 8.9 + Ac * (yc - yb) ** 2
    Ie = s['Ix'] + 0.85 * (It - s['Ix'])
    return (0.6 * Ie + 0.4 * s['Ix']) / s['Ix']


def comp_sec(sysn, sec):
    f = COMP_I.get((sysn, sec)) if COMPOSITE else None
    if f is None and COMPOSITE and sysn == 'mf' and 'd' in SEC.get(sec, {}):
        f = comp_factor_mf(sec)
    if not f:
        return sec
    name = sec + 'c'
    SEC.setdefault(name, dict(SEC[sec], Ix=SEC[sec]['Ix'] * f, bare=sec))
    return name


# floor and roof area loads, kPa (Canadian build-up; see loads.py)
LOADS = {
    'S01': dict(D=4.55, Droof=4.05, L=2.4, S=1.72),
    'S2':  dict(D=4.65, Droof=4.15, L=2.4, S=1.72),
    'T01': dict(D=4.26, Droof=2.35, L=2.4, S=1.72),
    'T2':  dict(D=3.86, Droof=2.56, L=2.4, S=1.72),
}

BUILD = {
    'S01': dict(N=12, nx=4, ny=4, sx=6000., sy=6000., sys='braced', mat='steel'),
    'S2':  dict(N=6, nx=4, ny=4, sx=6000., sy=6000., sys='mf', mat='steel'),
    'T01': dict(N=4, nx=4, ny=4, sx=6000., sy=6000., sys='glulam', mat='timber'),
    'T2':  dict(N=11, nx=8, ny=6, sx=3000., sy=4000., sys='clt', mat='timber'),
}
# default connection parameter (central case) per building
CONN = {'S01': 2.0, 'S2': 1.0, 'T01': 5e8, 'T2': 'lower'}

# ---- numerical-only variants of S01 with braced bays beside C3 (2026-12-03, candidates, not in the test matrix) ----
# Braces in the two X bays either side of C3 on its gridline, all storeys, in addition to the perimeter bracing.
#   S1W  chevron (inverted V), wind design, Winnipeg
#   S1E  chevron (inverted V), seismic design, Vancouver (CSA S16 Type LD CBF, capacity-designed chevron beams)
#   S1V  V braces from the bay midspan below up to the column tops, so C3's top is tied straight to the
#        foundation through the storey-1 braces (high-restraint bound), wind design, Winnipeg
# C3 itself stays the W310x97 specimen in all three.
for _k, _t, _site in (('S1W', 'chevron', 'Winnipeg'), ('S1E', 'chevron', 'Vancouver'), ('S1V', 'V', 'Winnipeg')):
    BUILD[_k] = dict(BUILD['S01'], c3b=_t, site=_site); LOADS[_k] = LOADS['S01']; CONN[_k] = CONN['S01']
# ---- M's layouts on gridline C (2026-12-03), numerical cases, braces in every storey, perimeter bracing kept ----
#   W1  wind, Winnipeg: tension-only X braces in the two end bays of gridline C (away from C3)
#   W2  wind, Winnipeg: one diagonal per bay from C3's top down to the bottom of the adjacent columns, tension-only
#   E1  seismic, Vancouver: same diagonals as W2, CSA S16 Type LD CBF (tension and compression)
#   E2  seismic, Vancouver: ductile EBF, shear links in the gridline-C beam right beside C3 (link-to-column moment
#       connection), braces from the adjacent column bottoms up to the link ends
for _k, _t, _site in (('W1', 'X_end', 'Winnipeg'), ('W2', 'diag_ten', 'Winnipeg'), ('E1', 'diag', 'Vancouver'), ('E2', 'ebf', 'Vancouver')):
    BUILD[_k] = dict(BUILD['S01'], c3b=_t, site=_site); LOADS[_k] = LOADS['S01']; CONN[_k] = CONN['S01']
BUILD['S01']['site'] = 'Winnipeg'
# S2E (2026-12-03, M: "S2 run siesic design too"): the S2 moment frame moved to Vancouver and designed as a
# CSA S16 Type LD MRF for NBC 2020 seismic loads (numerical case; the physical S2 is unchanged)
BUILD['S2']['site'] = 'Winnipeg'
BUILD['S2E'] = dict(BUILD['S2'], site='Vancouver'); LOADS['S2E'] = LOADS['S2']; CONN['S2E'] = CONN['S2']
BUILD['S2E_R'] = dict(BUILD['S2'], site='Vancouver'); LOADS['S2E_R'] = LOADS['S2']; CONN['S2E_R'] = CONN['S2']
MFSEC = {}                         # key -> {group: girder section} for the moment-frame girders (S2E), bare name
MFSEC_Y = {}                       # key -> {group: section} for the Y-direction gridline beams (weak-axis frames), default MFSEC
# S2E (2026-12-04): C3 (W310x97) is Class 3 (flange b/2t = 9.9 > 170/sqrt(Fy) = 9.09), so it cannot be a CSA S16 27.4.2.1
# Type LD MRF column.  The two gridlines through C3 (X frame j = ny/2, Y frame i = nx/2) are therefore not part of the SFRS:
# their beam-to-column connections stay moment-resisting in the building, but the SFRS is designed on a model with those
# connections released (build(..., sfrs_only=True)), and the gridline members are checked for drift compatibility (27.1.4).
MF_NONSFRS = {'S2E'}
# S2E_R (2026-12-06, M): S2E revised toward CSA S16-24. S2E (Type LD MRF) misses 27.4.2.1 (C3 Class 3), 27.4.2.2
# (strong column, 0.25 / 0.43 at C3), 27.4.3 (panel zone 7.8 at C3) and 27.4.4.2(b) (weak-axis beam-to-web moment
# connections). S2E_R is the same building redesigned as a Type MD MRF (Rd 3.5, Ro 1.5; 27.3 -> 27.2) with
# designs.py (maryam-golestani/hft-planning, seismic branch): capacity-designed columns (27.2.3.2, both axes),
# strong column in both directions, RBS girders, base-hinge axial limits. Remaining deviations: C3 W310x97 is Class 3
# (project constraint, taken as Class 2), panel-zone doubler at C3's top joint, weak-axis connections need the CISC
# guide or qualification tests. Same hazard as S2E (Adams et al. 2019, site class C).
MFSEC['S2E_R'] = {0: 'W360x79', 1: 'W360x79', 2: 'W360x79'}
S2E_R_COLS = {(0, 0, 0): 'W310x179', (0, 0, 1): 'W310x179', (0, 0, 2): 'W310x179', (0, 1, 0): 'W310x226', (0, 1, 1): 'W310x226', (0, 1, 2): 'W310x253', (0, 2, 0): 'W310x226', (0, 2, 1): 'W310x226', (0, 2, 2): 'W310x253', (0, 3, 0): 'W310x226', (0, 3, 1): 'W310x226', (0, 3, 2): 'W310x253', (0, 4, 0): 'W310x179', (0, 4, 1): 'W310x179', (0, 4, 2): 'W310x179', (1, 0, 0): 'W310x226', (1, 0, 1): 'W310x226', (1, 0, 2): 'W310x253', (1, 1, 0): 'W310x253', (1, 1, 1): 'W310x253', (1, 1, 2): 'W310x313', (1, 2, 0): 'W310x253', (1, 2, 1): 'W310x253', (1, 2, 2): 'W310x313', (1, 3, 0): 'W310x253', (1, 3, 1): 'W310x253', (1, 3, 2): 'W310x313', (1, 4, 0): 'W310x226', (1, 4, 1): 'W310x226', (1, 4, 2): 'W310x253', (2, 0, 0): 'W310x226', (2, 0, 1): 'W310x226', (2, 0, 2): 'W310x253', (2, 1, 0): 'W310x253', (2, 1, 1): 'W310x253', (2, 1, 2): 'W310x313', (2, 2, 0): 'W310x500', (2, 2, 1): 'W310x253', (2, 2, 2): 'W310x313', (2, 3, 0): 'W310x253', (2, 3, 1): 'W310x253', (2, 3, 2): 'W310x313', (2, 4, 0): 'W310x226', (2, 4, 1): 'W310x226', (2, 4, 2): 'W310x253', (3, 0, 0): 'W310x226', (3, 0, 1): 'W310x226', (3, 0, 2): 'W310x253', (3, 1, 0): 'W310x253', (3, 1, 1): 'W310x253', (3, 1, 2): 'W310x313', (3, 2, 0): 'W310x253', (3, 2, 1): 'W310x253', (3, 2, 2): 'W310x313', (3, 3, 0): 'W310x253', (3, 3, 1): 'W310x253', (3, 3, 2): 'W310x313', (3, 4, 0): 'W310x226', (3, 4, 1): 'W310x226', (3, 4, 2): 'W310x253', (4, 0, 0): 'W310x179', (4, 0, 1): 'W310x179', (4, 0, 2): 'W310x179', (4, 1, 0): 'W310x226', (4, 1, 1): 'W310x226', (4, 1, 2): 'W310x253', (4, 2, 0): 'W310x226', (4, 2, 1): 'W310x226', (4, 2, 2): 'W310x253', (4, 3, 0): 'W310x226', (4, 3, 1): 'W310x226', (4, 3, 2): 'W310x253', (4, 4, 0): 'W310x179', (4, 4, 1): 'W310x179', (4, 4, 2): 'W310x179'}
TONLY = ('X_end', 'diag_ten')      # tension-only brace layouts (wind)
TON_K = {'X_end': 0.5, 'diag_ten': 1.0}   # area factor when C3 pushes up (W2: the pair goes into tension; W1: one diagonal)
EBF_E = 1000.0                     # link length (mm)
LINKSEC = {}                       # key -> {group: section} for the gridline-C beams beside C3 (E2)
COLSEC = {}                        # key -> {(i, j, group): section} column overrides from lateral design
COLSEC['S2E_R'] = dict(S2E_R_COLS)
# brace sections per (line, storey group): line 'px' perimeter X bays, 'py' perimeter Y bays, 'c' bays beside C3;
# group 0/1/2 = storeys 1-4 / 5-8 / 9-12.  Filled by braced_c3.py design(); default = original S01 rule.
BRSEC = {}
GIRDER_C3 = {}   # key -> bare girder section for the chevron beams beside C3 (capacity design), else default
LINE_C3 = 'c'


# ---------- square HSS (CSA G40.21 350W class C), properties from b and t (rounded-corner area ~0.95 x sharp) ----------
def hss(b, t):
    A = b * b - (b - 2 * t) ** 2; I = (b ** 4 - (b - 2 * t) ** 4) / 12
    return dict(A=round(0.95 * A), r=round(math.sqrt(I / A), 1), E=E_S)


# depth d and web thickness w (mm) for link shear checks
for _n, (_d, _w) in {'W410x46': (403, 7.0), 'W410x60': (407, 7.7), 'W410x85': (417, 10.9), 'W460x74': (457, 9.0),
                     'W460x106': (469, 12.6), 'W530x101': (537, 10.9), 'W530x138': (549, 14.7), 'W610x125': (612, 11.9),
                     'W690x170': (693, 13.1), 'W760x196': (770, 15.6), 'W840x226': (851, 16.1), 'W920x289': (927, 19.4),
                     'W310x97': (308, 9.9), 'W310x118': (314, 11.9), 'W310x143': (323, 14.0), 'W310x179': (333, 18.0),
                     'W310x226': (348, 22.1), 'W310x253': (356, 24.4), 'W310x283': (365, 26.9), 'W310x67': (306, 8.5)}.items():
    SEC[_n].update(d=_d, w=_w)

# Flange width and thickness (mm), CISC Handbook, for the S16 Table 1 width-thickness classes
FLANGE = {'W310x97': (305, 15.4), 'W310x118': (307, 18.7), 'W310x143': (309, 22.9), 'W310x179': (313, 28.1),
          'W310x226': (317, 35.6), 'W310x253': (319, 39.6), 'W310x283': (322, 44.1),
          'W410x60': (178, 12.8), 'W460x74': (190, 14.5), 'W530x101': (210, 17.4), 'W610x125': (229, 19.6),
          'W690x170': (256, 23.6), 'W760x196': (268, 25.4)}



def c3_class3_util(sec, L, P, Mx, My, phi=0.9, Fy=350.0):
    """CSA S16 13.8 beam-column check of a Class 3 W shape (the W310x97 specimen: flange b/2t = 9.9 > 170/sqrt(Fy)):
    elastic section moduli, unit coefficients (U1 = 1); max of cross-section strength and overall member strength.
    P compression (N), moments in N mm."""
    s = SEC[sec]; bf, _ = FLANGE[sec]; Sy = s['Iy'] / (bf / 2)
    lam = L / min(s['rx'], s['ry']) * math.sqrt(Fy / (math.pi ** 2 * E_S))
    Cr = phi * s['A'] * Fy * (1 + lam ** 2.68) ** (-1 / 1.34)
    m = Mx / (phi * s['Sx'] * Fy) + My / (phi * Sy * Fy)
    return max(P / Cr + m, P / (phi * s['A'] * Fy) + m)


HSS = []
for b, t in [(89, 6.4), (102, 6.4), (102, 8.0), (127, 6.4), (127, 8.0), (127, 9.5), (152, 6.4), (152, 8.0), (152, 9.5),
             (152, 12.7), (178, 8.0), (178, 9.5), (178, 12.7), (203, 9.5), (203, 12.7), (254, 9.5), (254, 12.7),
             (305, 9.5), (305, 12.7), (305, 15.9)]:
    n = f'HSS{b}x{b}x{t}'
    SEC.setdefault(n, hss(b, t)); HSS.append(n)
HSS.sort(key=lambda n: SEC[n]['A'])



# brace and chevron-beam sizes from braced_c3.py design(), so every script builds the same S1W/S1E/S1V
import json as _json, os as _os
DESIGN_FILE = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'out', 'braced_design.json')
if _os.path.exists(DESIGN_FILE):
    for _k, _v in _json.load(open(DESIGN_FILE)).items():
        BRSEC[_k] = {(n[:-1], int(n[-1])): s for n, s in _v['brsec'].items()}
        if _v.get('girder'): GIRDER_C3[_k] = _v['girder']
        if _v.get('links'): LINKSEC[_k] = {int(g): x for g, x in _v['links'].items()}
        if _v.get('mf'): MFSEC[_k] = {int(g): x for g, x in _v['mf'].items()}
        if _v.get('mfy'): MFSEC_Y[_k] = {int(g): x for g, x in _v['mfy'].items()}
        if _v.get('cols'): COLSEC[_k] = {tuple(int(v) for v in c.split(',')): x for c, x in _v['cols'].items()}
LAT_FILE = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'out', 'lateral_loads.json')
LAT = {}
if _os.path.exists(LAT_FILE):
    for _k, _v in _json.load(open(LAT_FILE)).items():
        LAT[_k] = {c: {int(k): f for k, f in d.items()} for c, d in _v.items()}


def brace_line(b, p0, p1):
    (i0, j0), (i1, j1) = p0, p1
    if b.get('c3b') and j0 == j1 == b['ny'] // 2:
        return 'c'
    return 'px' if j0 == j1 else 'py'


def brace_sec(key, b, p0, p1, k):
    g = min(2, (k - 1) * 3 // b['N'])
    d = BRSEC.get(key, {}).get((brace_line(b, p0, p1), g))
    return d or ('HSS203x203x9.5' if k <= b['N'] / 2 else 'HSS178x178x8.0')


def col_section(key, k, i, j, b):
    """Column section for storey k (1-based) at grid (i, j)."""
    if b['mat'] == 'timber':
        return 'GL297x298'
    if key in ('S2', 'S2E', 'S2E_R'):
        c3 = (i, j) == (b['nx'] // 2, b['ny'] // 2)
        ov = COLSEC.get(key, {}).get((i, j, min(2, (k - 1) * 3 // b['N'])))
        if c3 and k == 1:
            return 'W310x97'
        if ov:
            return ov
        if k == 1:
            return 'W310x97' if c3 else 'W310x118'
        return 'W310x118' if k == 2 else 'W310x97'
    bc = {p for bay in brace_bays(key, b) for p in bay}
    if (i, j) == (b['nx'] // 2, b['ny'] // 2) and k == 1:
        return 'W310x97'   # the specimen stays W310x97 in every variant
    ov = COLSEC.get(key, {}).get((i, j, min(2, (k - 1) * 3 // b['N'])))
    if ov:
        return ov
    if (i, j) in bc and k <= 4:
        return 'W310x118'
    return 'W310x97' if k <= 8 else 'W310x67'


def brace_bays(key, b):
    """Perimeter bays with braces / CLT walls: list of ((i0,j0),(i1,j1))."""
    nx, ny = b['nx'], b['ny']
    if key == 'T2' and b['N'] > 6:   # 12 storeys: long CLT walls on all four sides (18 m along X, 16 m along Y), corners left open
        return ([((i, 0), (i + 1, 0)) for i in range(1, nx - 1)] + [((i, ny), (i + 1, ny)) for i in range(1, nx - 1)]
                + [((0, j), (0, j + 1)) for j in range(1, ny - 1)] + [((nx, j), (nx, j + 1)) for j in range(1, ny - 1)])
    if key == 'T2':
        return [((0, 2), (0, 4)), ((nx, 2), (nx, 4)), ((3, 0), (5, 0)), ((3, ny), (5, ny))]
    if b['sys'] == 'mf':
        return []
    if b['sys'] == 'braced':
        bays = [((1, 0), (2, 0)), ((2, 0), (3, 0)), ((1, ny), (2, ny)), ((2, ny), (3, ny)),
                ((0, 1), (0, 2)), ((0, 2), (0, 3)), ((nx, 1), (nx, 2)), ((nx, 2), (nx, 3))]
        if b.get('c3b'):
            jc = ny // 2
            if b['c3b'] == 'X_end':
                bays += [((0, jc), (1, jc)), ((nx - 1, jc), (nx, jc))]
            else:
                bays += [((nx // 2 - 1, jc), (nx // 2, jc)), ((nx // 2, jc), (nx // 2 + 1, jc))]
        return bays
    return [((1, 0), (2, 0)), ((2, ny), (3, ny)), ((0, 2), (0, 3)), ((nx, 1), (nx, 2))]


class Reg:
    def __init__(s):
        s.nodes = {}      # tag -> (x, y, z)
        s.grid = {}       # (i2, j2, k) -> tag, i2/j2 in half-bay units for steel
        s.elems = []      # dict(tag, kind, sec, n1, n2, w (N/mm per load case), L)
        s.springs = []
        s.kspring = {}
        s.masters = {}
        s.c3 = None


LATCASES = ('W', 'Wy', 'Ex', 'Ey', 'Tx', 'Ty')


def build(key, N=None, removed=False, conn=None, cases=None, with_loads=True, nlbr=False, ton=None, eps0=None, sfrs_only=False):
    """Build the OpenSees model. cases: dict of factors for D, L, S and the lateral unit cases (LATCASES), applied in
    one pattern (if None no load pattern is created).
    ton: tension-only brace model (W1, W2) for a linear run: 'slack' (gravity only: braces go slack, area ~ 0),
    'half' (lateral: A/2 on every diagonal, i.e. the stiffness of the tension diagonals), 'K' (C3 pushed up).
    Default from cases. eps0: {brace tag: initial strain} for the nonlinear tension-only braces (snug after dead load).
    sfrs_only: for keys in MF_NONSFRS, release the beam-end moments on the two gridlines through C3 (SFRS design model);
    element and node tags are the same as in the full model."""
    b = dict(BUILD[key]); N = N or b['N']; b['N'] = N
    if ton is None:
        cs = cases or {}
        ton = 'K' if cs.get('Pc3') else ('half' if any(cs.get(c) for c in LATCASES) else 'slack')
    R0ton = ton
    conn = CONN[key] if conn is None else conn
    ld = LOADS[key]
    ops.wipe(); ops.model('basic', '-ndm', 3, '-ndf', 6)
    R = Reg(); R.key = key; R.N = N; R.b = b; R.ton = R0ton; R.extra = {}; R.deferred = []
    nx, ny, sx, sy = b['nx'], b['ny'], b['sx'], b['sy']
    tag = [0]
    def newtag():
        tag[0] += 1; return tag[0]
    steel = b['mat'] == 'steel'
    # grid nodes: steel buildings get midspan nodes on X girders (half-bay in x)
    hx = 2 if b['sys'] in ('braced', 'mf') else 1
    for k in range(N + 1):
        for i2 in range(nx * hx + 1):
            for j in range(ny + 1):
                if i2 % hx and k == 0 and not (b.get('c3b') == 'V' and j == ny // 2 and i2 in (nx - 1, nx + 1)):
                    continue
                t = newtag(); xyz = (i2 * sx / hx, j * sy, k * H)
                ops.node(t, *xyz); R.nodes[t] = xyz; R.grid[(i2, j, k)] = t
    if b.get('c3b') == 'ebf':   # link-end nodes on gridline C at x = C3 -/+ e, every floor
        R.lk = {}
        for k in range(1, N + 1):
            for sd in (-1, 1):
                t = newtag(); xyz = ((nx // 2) * sx + sd * EBF_E, (ny // 2) * sy, k * H)
                ops.node(t, *xyz); R.nodes[t] = xyz; R.lk[(sd, k)] = t; R.extra.setdefault(k, []).append(t)
    for i in range(nx + 1):
        for j in range(ny + 1):
            ops.fix(R.grid[(i * hx, j, 0)], 1, 1, 1, 1, 1, 1)
    if b.get('c3b') == 'V':   # V braces of storey 1 land on the foundation at the bay midspans
        for i2 in (nx - 1, nx + 1):
            ops.fix(R.grid[(i2, ny // 2, 0)], 1, 1, 1, 1, 1, 1)
    ic, jc = nx // 2, ny // 2
    R.c3 = R.grid[(ic * hx, jc, 1)]; R.c3base = R.grid[(ic * hx, jc, 0)]
    # transforms
    ops.geomTransf('Linear', 1, 1.0, 0.0, 0.0)   # columns
    ops.geomTransf('Linear', 2, 0.0, 0.0, 1.0)   # beams
    mtag = [100]
    def emat(k):
        mtag[0] += 1; ops.uniaxialMaterial('Elastic', mtag[0], k); return mtag[0]
    def brace_mat(sec, Lb):
        """nonlinear brace (stress-strain): tension yield at RyFy = 460 MPa; compression peak at the S16 buckling
        stress with phi = 1 and RyFy, dropping to 30 % of it (post-buckling) over 4x the buckling strain."""
        s = SEC[sec]; fye = 460.0
        lam = Lb / s['r'] * math.sqrt(fye / (math.pi ** 2 * E_S))
        fcr = fye * (1 + lam ** 2.68) ** (-1 / 1.34)
        mtag[0] += 1; ec, et = fcr / E_S, fye / E_S
        ops.uniaxialMaterial('Hysteretic', mtag[0], fye, et, fye * 1.01, 20 * et, fye * 1.02, 100 * et,
                             -fcr, -ec, -0.3 * fcr, -5 * ec, -0.3 * fcr, -100 * ec, 1.0, 1.0, 0.0, 0.0, 0.0)
        return mtag[0]
    def elastic(n1, n2, sec, kind, transf, w=None, timo=False, rel=0):
        s = SEC[sec]; t = newtag()
        if timo:   # shear link: Timoshenko beam, vertical shear area d*w
            ops.element('ElasticTimoshenkoBeam', t, n1, n2, s['E'], s['G'], s['A'], s['J'], s['Ix'], s['Iy'],
                        s['A'] - s['d'] * s['w'], s['d'] * s['w'], 2)
        elif transf == 1:   # column: strong axis bending about local y (in X-Z plane)
            ops.element('elasticBeamColumn', t, n1, n2, s['A'], s['E'], s['G'], s['J'], s['Ix'], s['Iy'], 1)
        elif rel:   # moment release about local y (vertical-plane bending): 1 = i end, 2 = j end, 3 = both
            ops.element('elasticBeamColumn', t, n1, n2, s['A'], s['E'], s['G'], s['J'], s['Ix'], s['Iy'], 2, '-releasey', rel)
        else:
            ops.element('elasticBeamColumn', t, n1, n2, s['A'], s['E'], s['G'], s['J'], s['Ix'], s['Iy'], 2)
        x1, x2 = R.nodes[n1], R.nodes[n2]
        L = math.dist(x1, x2)
        e = dict(tag=t, kind=kind, sec=sec, n1=n1, n2=n2, L=L, w=w or {})
        R.elems.append(e); return e
    def spring_end(n, axis, kth):
        """aux node tied to n with rotational spring kth about global axis (3=X, 4=Y)."""
        t = newtag(); ops.node(t, *R.nodes[n]); R.nodes[t] = R.nodes[n]
        big_t, big_r = 1e9, 1e14
        mats = [emat(big_t), emat(big_t), emat(big_t), emat(big_r), emat(big_r), emat(big_r)]
        mats[axis] = emat(kth)
        et = newtag(); ops.element('zeroLength', et, n, t, '-mat', *mats, '-dir', 1, 2, 3, 4, 5, 6)
        kv = [big_t, big_t, big_t, big_r, big_r, big_r]; kv[axis] = kth
        R.kspring[et] = tuple(kv)
        R.springs.append(et); return t
    def beam(p, q, sec, kind, kth, w, rel=0):
        """beam between registry nodes p,q; kth None = rigid; axis by direction."""
        n1, n2 = R.grid[p], R.grid[q]
        axis = 4 if abs(R.nodes[n1][0] - R.nodes[n2][0]) > 1 else 3
        if kth is not None:
            n1 = spring_end(n1, axis, kth); n2 = spring_end(n2, axis, kth)
        e = elastic(n1, n2, sec, kind, 2, w, rel=rel); e['ends'] = (R.grid[p], R.grid[q]); return e
    # columns
    WALLN = {p for bay in brace_bays(key, b) for p in bay} if key == 'T2' else set()
    for k in range(1, N + 1):
        for i in range(nx + 1):
            for j in range(ny + 1):
                if removed and k == 1 and (i, j) == (ic, jc):
                    continue
                sec = col_section(key, k, i, j, b)
                if key == 'T2' and N > 6 and (i, j) in WALLN:   # node on a CLT wall line: the wall panel carries the axial force
                    e = elastic(R.grid[(i * hx, j, k - 1)], R.grid[(i * hx, j, k)], 'CLTW_V', 'wallv', 1); e['grid'] = (i, j, k); continue
                e = elastic(R.grid[(i * hx, j, k - 1)], R.grid[(i * hx, j, k)], sec, 'col', 1)
                e['grid'] = (i, j, k)
                if (i, j, k) == (ic, jc, 1): e['kind'] = 'spec'
    # floors
    kPa = 1e-3
    for k in range(1, N + 1):
        roof = k == N
        q = {'D': (ld['Droof'] if roof else ld['D']) * kPa, 'L': 0.0 if roof else ld['L'] * kPa, 'S': ld['S'] * kPa if roof else 0.0}
        sysn = b['sys']
        if sysn in ('braced', 'mf'):
            sg0 = 'W410x46' if sysn == 'braced' else MFSEC.get(key, {}).get(min(2, (k - 1) * 3 // N), 'W410x60')
            sg = comp_sec(sysn, sg0)
            if sysn == 'mf' and conn != 1.0:  # conn scales the (composite) girder I for the sweep
                base = sg
                sg = base + 'f%.2f' % conn
                SEC[sg] = dict(SEC[base], Ix=SEC[base]['Ix'] * conn)
            sgy = sg
            if sysn == 'mf' and key in MFSEC_Y:   # Y-direction gridline beams (weak-axis frames) sized separately
                sgy = comp_sec(sysn, MFSEC_Y[key].get(min(2, (k - 1) * 3 // N), sg0))
                if conn != 1.0:
                    SEC[sgy + 'f%.2f' % conn] = dict(SEC[sgy], Ix=SEC[sgy]['Ix'] * conn); sgy = sgy + 'f%.2f' % conn
            pin = sfrs_only and key in MF_NONSFRS     # release the gridline-C3 beam ends (SFRS design model)
            kgir = None if sysn == 'mf' else conn * E_S * SEC[sg0]['Ix'] / sx  # shear-tab spring on bare steel
            kinf = 1e6
            # girders along X on every gridline j (split at midspan nodes)
            for j in range(ny + 1):
                for i2 in range(nx * 2):
                    p, qn = (i2, j, k), (i2 + 1, j, k)
                    rigid_end = None
                    # spring only at column ends
                    n1, n2 = R.grid[p], R.grid[qn]
                    e_k = []
                    a = n1; c = n2
                    if kgir is not None and i2 % 2 == 0: a = spring_end(n1, 4, kgir)
                    if kgir is not None and i2 % 2 == 1: c = spring_end(n2, 4, kgir)
                    sgx = sg
                    if key in GIRDER_C3 and j == ny // 2 and nx - 2 <= i2 < nx + 2:
                        sgx = GIRDER_C3[key]     # capacity-designed chevron beam (bare steel)
                    g3 = min(2, (k - 1) * 3 // N)
                    if b.get('c3b') == 'ebf' and j == ny // 2 and nx - 2 <= i2 < nx + 2:
                        sgx = LINKSEC.get(key, {}).get(g3, 'W460x74')   # EBF beam = link section (bare steel)
                        if i2 in (nx - 1, nx):   # split at the link end; link rigidly connected to C3
                            sd = -1 if i2 == nx - 1 else 1; L_ = R.lk[(sd, k)]
                            if sd < 0:
                                e = elastic(a, L_, sgx, 'girder', 2, {}); e['ends'] = (n1, L_); e['half'] = True
                                e = elastic(L_, n2, sgx, 'girder', 2, {}, timo=True); e['ends'] = (L_, n2); e['link'] = True
                            else:
                                e = elastic(n1, L_, sgx, 'girder', 2, {}, timo=True); e['ends'] = (n1, L_); e['link'] = True
                                e = elastic(L_, c, sgx, 'girder', 2, {}); e['ends'] = (L_, n2); e['half'] = True
                            continue
                    rl = (1 if i2 % 2 == 0 else 2) if (pin and j == ny // 2) else 0
                    e = elastic(a, c, sgx, 'girder', 2, {}, rel=rl); e['ends'] = (n1, n2); e['half'] = True
            # Y beams every 3 m: gridlines (connect columns) and midlines (pinned infill)
            for i2 in range(nx * 2 + 1):
                trib = (sx / 2) * (0.5 if i2 in (0, nx * 2) else 1.0)
                w = {c: q[c] * trib for c in q}
                on_grid = i2 % 2 == 0
                sb = sgy if (sysn == 'mf' and on_grid) else comp_sec(sysn, 'W310x33')
                for j in range(ny):
                    if on_grid:
                        kb = None if sysn == 'mf' else conn * E_S * SEC[SEC[sb].get('bare', sb)]['Ix'] / sy
                        kind = 'beam'
                    else:
                        kb = kinf; kind = 'infill'
                    beam((i2, j, k), (i2, j + 1, k), sb, kind, kb, w, rel=3 if (pin and on_grid and i2 == nx) else 0)
        elif sysn == 'glulam':
            for j in range(ny + 1):
                trib = sy * (0.5 if j in (0, ny) else 1.0)
                w = {c: q[c] * trib for c in q}
                for i in range(nx):
                    beam((i, j, k), (i + 1, j, k), 'GL265x570', 'girder', conn, w)
            # CLT continuity strips on Y gridlines (stiffness only, no load)
            for i in range(nx + 1):
                for j in range(ny):
                    beam((i, j, k), (i, j + 1, k), 'CLT175x6000', 'clt', None, {})
        else:  # point-supported CLT grillage: 70 % major (Y, 4 m), 30 % minor (X, 3 m)
            for j in range(ny + 1):
                trib = sy * (0.5 if j in (0, ny) else 1.0)
                w = {c: 0.3 * q[c] * trib for c in q}
                for i in range(nx):
                    beam((i, j, k), (i + 1, j, k), 'CLT245min4000', 'clt', (1e7 if conn == 'lower' else None), w)
            for i in range(nx + 1):
                trib = sx * (0.5 if i in (0, nx) else 1.0)
                w = {c: 0.7 * q[c] * trib for c in q}
                for j in range(ny):
                    beam((i, j, k), (i, j + 1, k), 'CLT245maj3000', 'clt', None, w)
    # braces / walls in the braced bays, all storeys
    c3b = b.get('c3b')
    def brace_mat_t(sec, e0):
        """tension-only brace: yields at RyFy = 460 MPa; buckles at 1 % of that (slender rod, ~no compression); e0 = initial strain
        so that it is stress-free after the dead load (installed snug)"""
        s = SEC[sec]; fye = 460.0; et = fye / E_S
        mtag[0] += 1
        ops.uniaxialMaterial('Hysteretic', mtag[0], fye, et, fye * 1.01, 20 * et, fye * 1.02, 100 * et,
                             -0.01 * fye, -0.01 * et, -0.01 * fye, -0.1, -0.01 * fye, -1.0, 1.0, 1.0, 0.0, 0.0, 0.0)
        if e0:
            m0 = mtag[0]; mtag[0] += 1; ops.uniaxialMaterial('InitStrainMaterial', mtag[0], m0, e0)
        return mtag[0]
    for (p0, p1) in brace_bays(key, b):
        line = brace_line(b, p0, p1)
        (i0, j0), (i1, j1) = p0, p1
        for k in range(1, N + 1):
            if b['mat'] != 'steel':
                mt = emat(E_S)
                wsec = f'WALL_T2_{min(2, (k - 1) * 3 // N)}' if (key == 'T2' and N > 6) else 'WALL_EQ'
                for (na, nb) in [(R.grid[(i0, j0, k - 1)], R.grid[(i1, j1, k)]), (R.grid[(i1, j1, k - 1)], R.grid[(i0, j0, k)])]:
                    t = newtag(); ops.element('truss', t, na, nb, SEC[wsec]['A'], mt)
                    R.elems.append(dict(tag=t, kind='wall', sec=wsec, n1=na, n2=nb, L=math.dist(R.nodes[na], R.nodes[nb]), w={}))
                continue
            sec = brace_sec(key, b, p0, p1, k)
            ten = False
            G = lambda i, j, kk: R.grid[(i * 2, j, kk)]
            if line == 'c' and c3b == 'V':          # V: bottom midspan to top corners
                pairs = [(R.grid[(i0 * 2 + 1, j0, k - 1)], G(i0, j0, k)), (R.grid[(i0 * 2 + 1, j0, k - 1)], G(i1, j1, k))]
            elif line == 'c' and c3b == 'X_end':    # tension-only X
                pairs = [(G(i0, j0, k - 1), G(i1, j1, k)), (G(i1, j1, k - 1), G(i0, j0, k))]; ten = True
            elif line == 'c' and c3b in ('diag_ten', 'diag'):   # one diagonal: C3 top -> adjacent column bottom
                ic3 = nx // 2; io = i0 if i1 == ic3 else i1
                pairs = [(G(io, j0, k - 1), G(ic3, j0, k))]; ten = c3b == 'diag_ten'
            elif line == 'c' and c3b == 'ebf':      # adjacent column bottom -> link end
                ic3 = nx // 2; io = i0 if i1 == ic3 else i1; sd = -1 if io < ic3 else 1
                pairs = [(G(io, j0, k - 1), R.lk[(sd, k)])]
            elif j0 == j1:                          # chevron: bottom corners to the top midspan node
                top = R.grid[(i0 * 2 + 1, j0, k)]
                pairs = [(G(i0, j0, k - 1), top), (G(i1, j1, k - 1), top)]
            else:                                   # bay along Y: X diagonals (tension and compression)
                pairs = [(G(i0, j0, k - 1), G(i1, j1, k)), (G(i1, j1, k - 1), G(i0, j0, k))]
            for (na, nb) in pairs:
                Lb = math.dist(R.nodes[na], R.nodes[nb]); A = SEC[sec]['A']; t = newtag()
                if ten and nlbr:   # snug after the dead load: initial strain from a slack gravity run (eps0)
                    mt = brace_mat_t(sec, (eps0 or {}).get(t, 0.0))
                elif nlbr:
                    mt = brace_mat(sec, Lb)
                else:
                    mt = emat(E_S)
                    if ten:
                        A *= {'slack': 1e-6, 'half': 0.5, 'K': TON_K[c3b], 'full': 1.0}[ton]
                ops.element('truss', t, na, nb, A, mt)
                R.elems.append(dict(tag=t, kind='brace', sec=sec, n1=na, n2=nb, L=Lb, w={}, line=line,
                                    grp=min(2, (k - 1) * 3 // N), k=k, ten=ten))
    R.brace_mat_t = brace_mat_t
    # rigid diaphragms
    for k in range(1, N + 1):
        m = newtag(); xyz = (nx * sx / 2, ny * sy / 2 + 1.0, k * H)
        ops.node(m, *xyz); ops.fix(m, 0, 0, 1, 1, 1, 0)
        slaves = [R.grid[(i2, j, k)] for i2 in range(nx * hx + 1) for j in range(ny + 1)] + R.extra.get(k, [])
        ops.rigidDiaphragm(3, m, *slaves); R.masters[k] = m
    # column self-weight (N) at each column top
    R.colw = 1.0 if steel else 0.73  # N/mm
    if cases is not None:
        apply_loads(R, cases)
    return R


def add_ten_braces(R):
    """add the tension-only braces (nonlinear model) to the deformed structure, stress-free: initial strain cancels
    the strain the current node displacements impose (braces installed snug after the dead load)."""
    for d in R.deferred:
        xa, xb = R.nodes[d['n1']], R.nodes[d['n2']]
        ua, ub = ops.nodeDisp(d['n1'])[:3], ops.nodeDisp(d['n2'])[:3]
        L = d['L']; dl = sum((xb[i] - xa[i]) * (ub[i] - ua[i]) for i in range(3)) / L
        mt = R.brace_mat_t(d['sec'], -dl / L)
        ops.element('truss', d['tag'], d['n1'], d['n2'], SEC[d['sec']]['A'], mt)
        R.elems.append(dict(d, kind='brace', w={}, ten=True))
    R.deferred = []


def wind_forces(R):
    """NBC 2020 static wind, Winnipeg q50 = 0.45 kPa, Cg = 2.0, Cp net 1.3; returns storey forces (N)."""
    q = 0.45e-3; Bw = R.b['nx'] * R.b['sx']
    F = {}
    for k in range(1, R.N + 1):
        z = k * H / 1000.0
        Ce = max(0.9, (z / 10.0) ** 0.2)
        trib_h = H * (0.5 if k == R.N else 1.0)
        F[k] = q * Ce * 2.0 * 1.3 * Bw * trib_h
    return F


def apply_loads(R, f):
    """f: dict of factors for 'D','L','S','W' (W = +X wind)."""
    ops.timeSeries('Linear', 1); ops.pattern('Plain', 1, 1)
    for e in R.elems:
        if e['w']:
            wz = -sum(f.get(c, 0.0) * e['w'].get(c, 0.0) for c in ('D', 'L', 'S'))
            if wz:
                ops.eleLoad('-ele', e['tag'], '-type', '-beamUniform', 0.0, wz)
    if f.get('D'):
        for e in R.elems:
            if e['kind'] in ('col', 'spec', 'wallv'):
                ops.load(e['n2'], 0, 0, -f['D'] * R.colw * e['L'], 0, 0, 0)
    lat = LAT.get(R.key, {})
    for c in LATCASES:
        if not f.get(c):
            continue
        tab = lat.get(c) or ({k: v for k, v in wind_forces(R).items()} if c == 'W' else {})
        for k, Fk in tab.items():
            v = [0.0] * 6
            v[{'W': 0, 'Ex': 0, 'Wy': 1, 'Ey': 1, 'Tx': 5, 'Ty': 5}[c]] = f[c] * Fk
            ops.load(R.masters[k], *v)
    if f.get('Pc3'):
        ops.load(R.c3, 0, 0, f['Pc3'], 0, 0, 0)


def solve():
    ops.system('UmfPack'); ops.numberer('RCM'); ops.constraints('Transformation')
    ops.integrator('LoadControl', 1.0); ops.algorithm('Linear'); ops.analysis('Static')
    ok = ops.analyze(1)
    if ok != 0:
        raise RuntimeError('analysis failed')


def c3_stiffness(key, N=None, conn=None):
    R = build(key, N=N, removed=True, conn=conn, cases={'Pc3': 1000.0})
    solve()
    u = ops.nodeDisp(R.c3, 3)
    return 1000.0 / u / 1000.0, R   # kN/mm
