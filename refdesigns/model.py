"""HFP reference buildings: OpenSeesPy 3D linear models (units N, mm, MPa).

Buildings
  S01  braced steel, composite deck (composite beam I, see COMP_I), 12 storeys, 4x4 bays of 6 m (tests S0, S1)
  S2   steel moment frame, 6 storeys (user's OpenSees reference building)
  T01  glulam girders + 5-ply CLT + 60 mm topping, 4 storeys (tests T0, T1)
  T2   point-supported 7-ply CLT on 3 x 4 m grid, 6 storeys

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
    'GL297x298': dict(A=297*298, Ix=297*298**3/12, Iy=298*297**3/12, J=0.141*298*297**3, b=297, d=298, E=E_GL, G=G_GL),
    'GL265x570': dict(A=265*570, Ix=265*570**3/12, Iy=570*265**3/12, J=0.25*570*265**3, b=265, d=570, E=E_GL, G=G_GL),
    # CLT strips: EI per metre width from layer stack (longitudinal layers only)
    'CLT175x6000': dict(A=175*6000*0.6, Ix=3.54e8*6, Iy=1e12, J=1e9, E=11700.0, G=500.0, w=6000, Mr_per_m=87e6),
    'CLT245maj3000': dict(A=245*3000*0.57, Ix=8.72e8*3, Iy=1e12, J=1e9, E=11700.0, G=500.0, w=3000, Mr_per_m=154e6),
    'CLT245min4000': dict(A=245*4000*0.43, Ix=3.54e8*4, Iy=1e12, J=1e9, E=9000.0, G=500.0, w=4000, Mr_per_m=40e6),
    'WALL_EQ': dict(A=20000.0, r=1e9, E=E_S),
}

# CISC W shapes and square HSS (data/cisc_shapes.json, from the CISC shape tables); existing entries are kept.
import json as _js, os as _o
_CISC = _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), 'data', 'cisc_shapes.json')
if _o.path.exists(_CISC):
    for _n, _v in _js.load(open(_CISC)).items():
        if _n.startswith('W'):
            SEC.setdefault(_n, dict(A=_v['A'], Ix=_v['Ix'], Iy=_v['Iy'], J=_v['J'], Zx=_v['Zx'], Zy=_v['Zy'], Sx=_v['Sx'],
                                    Sy=_v['Sy'], rx=_v['rx'], ry=_v['ry'], d=_v['d'], b=_v['b'], t=_v['t'], w=_v['w'],
                                    Cw=_v['Cw'], m=_v['m'], E=E_S, G=G_S))
        else:
            SEC.setdefault(_n, dict(A=_v['A'], r=_v['r'], I=_v['I'], Z=_v['Z'], bt=_v['bt'], b=_v['b'], t=_v['t'], m=_v['m'], E=E_S))
    for _n in list(SEC):     # geometry for the repo's own W entries (from CISC)
        if _n.startswith('W') and 'd' not in SEC[_n]:
            _v = _js.load(open(_CISC)).get(_n)
            if _v: SEC[_n].update(d=_v['d'], b=_v['b'], t=_v['t'], w=_v['w'], Cw=_v['Cw'], Sy=_v['Sy'], m=_v['m'])

# ---- composite floors (steel buildings) ----
# 76 mm deck + 65 mm cover (140 mm slab), f'c 25 MPa, Ec = 4500*sqrt(f'c) = 22.5 GPa, n = 8.9.
# Transformed I with b_e = min(L/4, spacing), concrete above the ribs only; S16 cl. 17.3.2 effective
# I_e = I_s + 0.85 (I_t - I_s) (full shear connection).  Braced building beams: positive moment -> I_e.
# Moment-frame girders: hogging at the columns -> I = 0.6 I_e + 0.4 I_s (AISC 360 Comm. I3 practice).
# Flexural strength checks still use the bare steel section (conservative).
COMPOSITE = True
COMP_I = {('braced', 'W410x46'): 3.03, ('braced', 'W310x33'): 3.83,
          ('mf', 'W410x60'): 2.04, ('mf', 'W310x33'): 3.83}


def comp_factor(sysn, sec):
    """I_composite / I_steel by the COMP_I rule above (b_e = 1500 mm, 65 mm concrete over 76 mm ribs, n = 8.9);
    reproduces COMP_I (W410x60 mf 2.04, W410x46 braced 3.03) and is used for sections not listed there."""
    s = SEC[sec]; As, Is = s['A'], s['Ix']; d = s.get('d') or 2 * math.sqrt(s['Ix'] / s['A']) * 1.2
    bc, tc = 1500 / 8.9, 65.0; Ac = bc * tc; yc = d + 76 + tc / 2; ys = d / 2
    yb = (As * ys + Ac * yc) / (As + Ac)
    It = Is + As * (yb - ys) ** 2 + bc * tc ** 3 / 12 + Ac * (yc - yb) ** 2
    Ie = Is + 0.85 * (It - Is)
    return round((0.6 * Ie + 0.4 * Is) / Is if sysn == 'mf' else Ie / Is, 2)


def comp_sec(sysn, sec):
    f = COMP_I.get((sysn, sec)) if COMPOSITE else None
    if COMPOSITE and f is None and SEC.get(sec, {}).get('d'):
        f = comp_factor(sysn, sec)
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
    'T2':  dict(N=6, nx=8, ny=6, sx=3000., sy=4000., sys='clt', mat='timber'),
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
# brace sections per (line, storey group): line 'px' perimeter X bays, 'py' perimeter Y bays, 'c' bays beside C3;
# group 0/1/2 = storeys 1-4 / 5-8 / 9-12.  Filled by braced_c3.py design(); default = original S01 rule.
BRSEC = {}
GIRDER_C3 = {}   # key -> bare girder section for the chevron beams beside C3 (capacity design), else default
LINE_C3 = 'c'

# ---- seismic design variants (seismic_design.py, 2026-12-03) ----
# Filled by seismic_design.py from out/seismic_design_<key>.json; empty for the original buildings, which are unchanged.
COLSEC = {}    # key -> {(i, j, k): section}, overrides col_section()
BEAMSEC = {}   # key -> {('X' | 'Y', k): bare section} for moment-frame girders/beams on gridlines
BRBEAM = {}    # key -> {(line, k): bare section} chevron beams in braced X bays ('px' perimeter, 'c' beside C3)
ORIENT = {}    # key -> 'checker': column strong axis along X where (i + j) is even, along Y otherwise;
               #        'alt': same checkerboard orientations, but every beam end stays moment-connected
               #               (symmetric moment frame: both directions get the same mix of strong/weak columns);
               #        moment-frame beams are pinned where they meet a column's weak axis
SITE = {}      # key -> dict(name, q50 (kPa)); roof snow is set in LOADS[key]['S']
GIRDSEC = {}  # key -> bare section for the gravity girders of braced buildings (default W410x46, sized for 6 m bays)
MFLINES = {}  # key -> dict(X=set of j gridlines whose X girders are moment frames, Y=set of i gridlines whose Y
              #            gridline beams are): absent = every line is a moment frame. Beams of the other (gravity)
              #            lines connect through shear tabs, 2 EI/L, like the braced buildings.
MFBEAMSEC = {}  # key -> {('X'|'Y', k): bare section} for the beams of the lateral lines (gravity lines use BEAMSEC)
INFILL = {}    # key -> bare section for infill beams (and braced-building Y gridline beams), default W310x33
GRAVCOL = {}   # key -> set of (i, j): moment-frame columns made gravity-only (all beams pinned to them)
BRSKIP = {}    # key -> set of brace ids left out of the model (tension-only braces that would be in compression)
TONLY = set()  # keys whose braces are tension-only (nonlinear brace material carries ~no compression)

# ---- reference designs on the C3 gridlines (seismic branch, 2026-12-03) ----
# Same layout on the gridlines through C3 (X line j = 2, Y line i = 2, lines 'cx' / 'cy') and, for torsional
# resistance, on the perimeter gridlines (j = 0, 4 and i = 0, 4, lines 'px' / 'py'):
#   W1 'xend'  X braces in the end bays, tension-only, wind design, Winnipeg
#   W2 'c3v'   one diagonal per bay from the outer column base up to C3's top, tension-only, wind, Winnipeg
#   E1 'c3v'   same geometry, tension-compression, CSA S16 Type LD CBF, Vancouver
#   E2 'ebf'   diagonals to link nodes at e from C3; links between C3 and the brace points, Type D EBF, Vancouver
#   MF         moment frame (repo S2 layout: all beam ends moment-connected), Winnipeg and Montreal
# 6 and 12 storeys each. C3 (ground storey, middle) is the W310x97 specimen in every design.
for _n in (6, 12):
    for _s in ('WPG', 'MTL'):
        BUILD[f'MF{_n}_{_s}'] = dict(N=_n, nx=4, ny=4, sx=6000., sy=6000., sys='mf', mat='steel', site=_s, ref='S2')
    for _c, _lay, _s in (('W1', 'xend', 'WPG'), ('W2', 'c3v', 'WPG'), ('E1', 'c3v', 'VAN'), ('E2', 'ebf', 'VAN')):
        BUILD[f'{_c}_{_n}'] = dict(N=_n, nx=4, ny=4, sx=6000., sy=6000., sys='braced', mat='steel', lay=_lay, site=_s,
                                   ref='S01', e=1000.0)
# ---- Masoud's layouts (masoud-adelzadeh/hft-planning, main, 2026-12-03), rebuilt here and designed by designs.py ----
# His S01 perimeter bracing is kept: chevrons in the two middle X bays of gridlines j = 0 and 4 (line 'px'), X braces in
# the two middle Y bays of gridlines i = 0 and 4 ('py'). Bracing on C3's X gridline (j = 2, line 'cx'), every storey:
#   M_S01  his base building (S0/S1): perimeter bracing only, nothing on gridline C, wind, Winnipeg
#   M_S1W  chevrons in the two bays beside C3, wind, Winnipeg         M_S1E  same, seismic (Type LD CBF), Vancouver
#   M_S1V  V braces in the two bays beside C3 (C3's top tied to the storey-1 braces), wind, Winnipeg
#   M_W1   X braces in the two end bays, tension-only, wind, Winnipeg
#   M_W2   one diagonal per bay from the outer column base up to C3's top, tension-only, wind, Winnipeg
#   M_E1   same diagonals, tension-compression Type LD CBF, Vancouver
#   M_E2   EBF: links (e = 1.0 m) in the gridline-C beam beside C3, braces from the outer column bases, Vancouver
#   M_S2 / M_S2E  his S2 moment frame, 6 storeys, Winnipeg / Vancouver
# Only the 'cx' braces of M_W1 / M_W2 are tension-only (as in his model); his perimeter braces carry compression.
MASOUD = {'M_S01': ('none', 'WPG', 'CBF'), 'M_S1W': ('chevron', 'WPG', 'CBF'), 'M_S1E': ('chevron', 'VAN', 'E1'), 'M_S1V': ('V', 'WPG', 'CBF'),
          'M_W1': ('X_end', 'WPG', 'W'), 'M_W2': ('diag_ten', 'WPG', 'W'), 'M_E1': ('diag', 'VAN', 'E1'),
          'M_E2': ('ebf', 'VAN', 'ME2'), 'M_S2': (None, 'WPG', 'MF'), 'M_S2E': (None, 'VAN', 'MF')}
for _k, (_t, _s, _f) in MASOUD.items():
    if _t is None:
        BUILD[_k] = dict(N=6, nx=4, ny=4, sx=6000., sy=6000., sys='mf', mat='steel', site=_s, ref='S2', fam=_f, masoud=_k[2:])
    else:
        BUILD[_k] = dict(N=12, nx=4, ny=4, sx=6000., sy=6000., sys='braced', mat='steel', lay='m', c3b=_t, site=_s,
                         ref='S01', e=1000.0, fam=_f, masoud=_k[2:])
# 2026-12-14 counterparts so every gridline-C bracing layout exists for wind (Winnipeg) and seismic (Vancouver):
#   M_S01E  his perimeter-only bracing, seismic (Type LD CBF), Vancouver      M_S1VE  V braces beside C3, seismic
#   M_E1W   diagonals into C3's top, tension-compression, wind              M_E2W   EBF geometry (links elastic), wind
# and 6-5-5-6 m versions (5 m bays beside C3) of the two key braced cases: M_S01_65, M_S1W_65.
for _k, (_t, _s, _f) in {'M_S01E': ('none', 'VAN20', 'E1'), 'M_S1VE': ('V', 'VAN20', 'E1'),
                         'M_E1W': ('diag', 'WPG', 'CBF'), 'M_E2W': ('ebf', 'WPG', 'CBF')}.items():
    BUILD[_k] = dict(N=12, nx=4, ny=4, sx=6000., sy=6000., sys='braced', mat='steel', lay='m', c3b=_t, site=_s,
                     ref='S01', e=1000.0, fam=_f, masoud=_k[2:])
# storey-count variants to match C3's fire load between the low- and high-restraint braced pair (Winnipeg)
BUILD['M_S01_10'] = dict(BUILD['M_S01'], N=10)
BUILD['M_S1W_14'] = dict(BUILD['M_S1W'], N=14)
# 2026-12-14: 6-storey braced twins of the 6-storey moment frames (same plan, same storey height)
BUILD['M_S01_6'] = dict(BUILD['M_S01'], N=6)
BUILD['M_S1W_6'] = dict(BUILD['M_S1W'], N=6)
for _k, _b in (('M_S01_65', 'M_S01'), ('M_S1W_65', 'M_S1W')):
    BUILD[_k] = dict(BUILD[_b], bx=[6000., 5000., 5000., 6000.], by=[6000., 5000., 5000., 6000.])
# 6-storey Vancouver moment frames on Masoud's NBC 2020 hazard set (his S2E): his S2 layout, designed by designs.py
# as a Type MD MRF (MFV_MD) and as a Type LD MRF (MFV_LD)
# MFV_107: MFV_MD with the specimen designed as W310x107 (Class 2 flange, b/2t = 9.0 < 170/sqrt(350) = 9.09), so the
# column class assumption disappears; the physical test then substitutes the W310x97 specimen (-5% A, -10% Ix).
for _k, _f in (('MFV_MD', 'MF'), ('MFV_LD', 'MFLD'), ('MFV_107', 'MF')):
    BUILD[_k] = dict(N=6, nx=4, ny=4, sx=6000., sy=6000., sys='mf', mat='steel', site='VAN20', ref='S2', fam=_f, masoud='S2E')
BUILD['MF6_WPG_K'] = dict(BUILD['MF6_WPG'])     # MF6_WPG with deeper girders (designs.BEAMMIN) for a stiffer C3 restraint
# 6-storey Winnipeg wind-braced buildings with 8 m x 8 m bays (1.78x the 6 m tributary area, so C3 = W310x97 reaches
# eta about 0.9 at 6 storeys / 1 h), Masoud's perimeter bracing plus gridline-C bracing tied to C3's line:
#   B8_CH chevrons beside C3, B8_V V braces into C3's top, B8_DT tension-only diagonals into C3's top
for _k, _t in (('B8_CH', 'chevron'), ('B8_V', 'V'), ('B8_DT', 'diag_ten')):
    BUILD[_k] = dict(N=6, nx=4, ny=4, sx=8000., sy=8000., sys='braced', mat='steel', lay='m', c3b=_t, site='WPG',
                     ref='S01', e=1000.0, fam=('W' if _t == 'diag_ten' else 'CBF'), masoud='B8')
# Symmetric Winnipeg moment frames (ORIENT 'alt': column strong axes alternate in a checkerboard so X and Y have
# the same lateral stiffness; C3 at (2,2) keeps its strong axis along X; every beam end stays moment-connected):
# MFS_B6 / MFS_B7 / MFS_B8 = 6 storeys with 6 / 7 / 8 m bays, Winnipeg
for _k, _sp in (('MFS_B6', 6000.), ('MFS_B7', 7000.), ('MFS_B8', 8000.)):
    BUILD[_k] = dict(BUILD['MF6_WPG'], sx=_sp, sy=_sp); ORIENT[_k] = 'alt'
BUILD['MFS_12'] = dict(BUILD['MF12_WPG']); ORIENT['MFS_12'] = 'alt'   # 12-storey symmetric Winnipeg moment frame
# Unequal bays: 5 m bays on both sides of C3 (stiffer restraint, K ~ EI/L^3), outer bays 6 m (MFU_65) or 7 m (MFU_75);
# symmetric 'alt' orientation, 6 storeys, Winnipeg
for _k, _bo in (('MFU_65', 6000.), ('MFU_75', 7000.)):     # repo orientation (geometry symmetric, design as the repo)
    BUILD[_k] = dict(BUILD['MF6_WPG'], bx=[_bo, 5000., 5000., _bo], by=[_bo, 5000., 5000., _bo])
TONLY_LINES = {'M_W1': {'cx'}, 'M_W2': {'cx'}, 'B8_DT': {'cx'}}   # keys whose tension-only braces are on some lines only
for _k, _v in list(BUILD.items()):
    if _v.get('ref'):
        LOADS[_k] = dict(LOADS[_v['ref']]); CONN[_k] = CONN[_v['ref']]
TONLY.update({'W1_6', 'W1_12', 'W2_6', 'W2_12', 'M_W1', 'M_W2', 'B8_DT'})
# MFU_S: MFU_65 with storage / light-industrial floors (Group F3: 1 h fire resistance allowed to 6 storeys,
# NBC 3.2.2.84), L = 4.8 kPa, live-load reduction case (3)
# Lateral-system layouts on the two kept geometries (office, Winnipeg, repo orientation, 6 storeys):
#   MFP_66 / MFP_65  Tremblay-style: moment frames on the perimeter gridlines only (X frames on j = 0, 4;
#                    Y frames on i = 0, 4); every interior line, C3's included, is a gravity frame on shear tabs
#   MFC_66 / MFC_65  the inverse: only the two central gridlines through C3 are moment frames; perimeter gravity
_B65 = [6000., 5000., 5000., 6000.]
for _k, _bx, _ln in (('MFP_66', None, dict(X={0, 4}, Y={0, 4})), ('MFP_65', _B65, dict(X={0, 4}, Y={0, 4})),
                     ('MFC_66', None, dict(X={2}, Y={2})), ('MFC_65', _B65, dict(X={2}, Y={2}))):
    BUILD[_k] = dict(BUILD['MF6_WPG'], **(dict(bx=list(_bx), by=list(_bx)) if _bx else {}))
    MFLINES[_k] = _ln; LOADS[_k] = dict(LOADS['S2']); CONN[_k] = CONN['S2']
# MW1_107 / MW3_107: Winnipeg (wind, SC0) with only the middle gridline {2}, or the middle three {1,2,3}, as
# lateral lines both ways; MV3_107: the Vancouver (Masoud's S2E hazard) Type MD MRF with only the middle three
# gridlines as the SFRS. All three design C3 as W310x107 (designs.C3SEC); the test substitutes the W310x97 specimen.
for _k, _ln in (('MW1_107', dict(X={2}, Y={2})), ('MW3_107', dict(X={1, 2, 3}, Y={1, 2, 3}))):
    BUILD[_k] = dict(BUILD['MF6_WPG'], fam='MF')
    MFLINES[_k] = _ln; LOADS[_k] = dict(LOADS['S2']); CONN[_k] = CONN['S2']
BUILD['MV3_107'] = dict(BUILD['MFV_107'])
MFLINES['MV3_107'] = dict(X={1, 2, 3}, Y={1, 2, 3})
LOADS['MV3_107'] = dict(LOADS['MFV_107'] if 'MFV_107' in LOADS else LOADS['S2']); CONN['MV3_107'] = CONN['S2']
BUILD['MFU_S'] = dict(BUILD['MFU_65'])
LOADS['MFU_S'] = dict(LOADS['S2'], L=4.8); CONN['MFU_S'] = CONN['S2']
# MFU_X: 5 m bays beside C3 along X (stiff girders), 7 m beside C3 along Y (tributary back to 5 x 7 = 35 m2);
# plan 24 x 24 m, office, symmetric 'alt'
BUILD['MFU_X'] = dict(BUILD['MF6_WPG'], bx=[7000., 5000., 5000., 7000.], by=[5000., 7000., 7000., 5000.])
ORIENT['MFU_X'] = 'alt'; LOADS['MFU_X'] = dict(LOADS['S2']); CONN['MFU_X'] = CONN['S2']
BUILD['MFU_XS'] = dict(BUILD['MFU_X'])     # MFU_X with storage / light-industrial floors (L = 4.8 kPa, Group F3)
ORIENT['MFU_XS'] = 'alt'; LOADS['MFU_XS'] = dict(LOADS['S2'], L=4.8); CONN['MFU_XS'] = CONN['S2']
BUILD['MFU_XH'] = dict(BUILD['MFU_X'])     # MFU_X as heavy storage: specified L = 8.5 kPa (warehouse racking)
ORIENT['MFU_XH'] = 'alt'; LOADS['MFU_XH'] = dict(LOADS['S2'], L=8.5); CONN['MFU_XH'] = CONN['S2']


def ton_line(key, line):
    """True if braces of this line are tension-only in building key"""
    return key in TONLY and (key not in TONLY_LINES or line in TONLY_LINES[key])


def strong_x(key, i, j):
    return ORIENT.get(key) not in ('checker', 'alt') or (i + j) % 2 == 0


# ---------- square HSS (CSA G40.21 350W class C), properties from b and t (rounded-corner area ~0.95 x sharp) ----------
def hss(b, t):
    A = b * b - (b - 2 * t) ** 2; I = (b ** 4 - (b - 2 * t) ** 4) / 12
    return dict(A=round(0.95 * A), r=round(math.sqrt(I / A), 1), E=E_S)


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


def brace_line(b, p0, p1):
    (i0, j0), (i1, j1) = p0, p1
    if b.get('lay') == 'm':
        if j0 == j1: return 'cx' if j0 == b['ny'] // 2 else 'px'
        return 'py'
    if b.get('lay'):
        if j0 == j1: return 'cx' if j0 == b['ny'] // 2 else 'px'
        return 'cy' if i0 == b['nx'] // 2 else 'py'
    if b.get('c3b') and j0 == j1 == b['ny'] // 2:
        return 'c'
    return 'px' if j0 == j1 else 'py'


def brace_sec(key, b, p0, p1, k):
    g = min(2, (k - 1) * 3 // b['N'])
    d = BRSEC.get(key, {}).get((brace_line(b, p0, p1), g))
    return d or ('HSS203x203x9.5' if k <= b['N'] / 2 else 'HSS178x178x8.0')


def col_section(key, k, i, j, b):
    """Column section for storey k (1-based) at grid (i, j)."""
    ov = COLSEC.get(key, {}).get((i, j, k))
    if ov:
        return ov
    if b['mat'] == 'timber':
        return 'GL297x298'
    if key == 'S2':
        c3 = (i, j) == (b['nx'] // 2, b['ny'] // 2)
        if k == 1:
            return 'W310x97' if c3 else 'W310x118'
        return 'W310x118' if k == 2 else 'W310x97'
    bc = {p for bay in brace_bays(key, b) for p in bay}
    if (i, j) == (b['nx'] // 2, b['ny'] // 2) and k == 1:
        return 'W310x97'   # the specimen stays W310x97 in every variant
    if (i, j) in bc and k <= 4:
        return 'W310x118'
    return 'W310x97' if k <= 8 else 'W310x67'


def brace_bays(key, b):
    """Perimeter bays with braces / CLT walls: list of ((i0,j0),(i1,j1))."""
    nx, ny = b['nx'], b['ny']
    if key == 'T2':
        return [((0, 2), (0, 4)), ((nx, 2), (nx, 4)), ((3, 0), (5, 0)), ((3, ny), (5, ny))]
    if b['sys'] == 'mf':
        return []
    if b['sys'] == 'braced' and b.get('lay') == 'm':
        ic, jc = nx // 2, ny // 2
        bays = [((1, 0), (2, 0)), ((2, 0), (3, 0)), ((1, ny), (2, ny)), ((2, ny), (3, ny)),
                ((0, 1), (0, 2)), ((0, 2), (0, 3)), ((nx, 1), (nx, 2)), ((nx, 2), (nx, 3))]
        if b['c3b'] == 'none':
            return bays
        if b['c3b'] == 'X_end':
            return bays + [((0, jc), (1, jc)), ((nx - 1, jc), (nx, jc))]
        return bays + [((ic - 1, jc), (ic, jc)), ((ic, jc), (ic + 1, jc))]
    if b['sys'] == 'braced' and b.get('lay'):
        ic, jc = nx // 2, ny // 2
        XL, YL = (0, jc, ny), (0, ic, nx)
        if b['lay'] == 'xend':
            return [p for j in XL for p in (((0, j), (1, j)), ((nx - 1, j), (nx, j)))] + \
                   [p for i in YL for p in (((i, 0), (i, 1)), ((i, ny - 1), (i, ny)))]
        return [p for j in XL for p in (((ic - 1, j), (ic, j)), ((ic, j), (ic + 1, j)))] + \
               [p for i in YL for p in (((i, jc - 1), (i, jc)), ((i, jc), (i, jc + 1)))]
    if b['sys'] == 'braced':
        bays = [((1, 0), (2, 0)), ((2, 0), (3, 0)), ((1, ny), (2, ny)), ((2, ny), (3, ny)),
                ((0, 1), (0, 2)), ((0, 2), (0, 3)), ((nx, 1), (nx, 2)), ((nx, 2), (nx, 3))]
        if b.get('c3b'):
            jc = ny // 2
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


def build(key, N=None, removed=False, conn=None, cases=None, with_loads=True, nlbr=False):
    """Build the OpenSees model. cases: dict case->{'D':f,'L':f,'S':f,'W':f} factors applied in one pattern
    (if None no load pattern is created)."""
    b = dict(BUILD[key]); N = N or b['N']; b['N'] = N
    conn = CONN[key] if conn is None else conn
    ld = LOADS[key]
    ops.wipe(); ops.model('basic', '-ndm', 3, '-ndf', 6)
    R = Reg(); R.key = key; R.N = N; R.b = b
    nx, ny, sx, sy = b['nx'], b['ny'], b['sx'], b['sy']
    bxs = [float(w) for w in b.get('bx', [sx] * nx)]; bys = [float(w) for w in b.get('by', [sy] * ny)]
    X2 = [0.0]
    for w in bxs: X2 += [X2[-1] + w / 2.0, X2[-1] + w]
    Yg = [0.0]
    for w in bys: Yg.append(Yg[-1] + w)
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
                t = newtag(); xyz = ((X2[i2] if hx == 2 else i2 * sx), Yg[j], k * H)
                ops.node(t, *xyz); R.nodes[t] = xyz; R.grid[(i2, j, k)] = t
    for i in range(nx + 1):
        for j in range(ny + 1):
            ops.fix(R.grid[(i * hx, j, 0)], 1, 1, 1, 1, 1, 1)
    if b.get('c3b') == 'V':   # V braces of storey 1 land on the foundation at the bay midspans
        for i2 in (nx - 1, nx + 1):
            ops.fix(R.grid[(i2, ny // 2, 0)], 1, 1, 1, 1, 1, 1)
    ic, jc = nx // 2, ny // 2
    R.c3 = R.grid[(ic * hx, jc, 1)]; R.c3base = R.grid[(ic * hx, jc, 0)]
    R.links = {}
    if b.get('lay') == 'ebf':          # link-end nodes at e from the middle column of each braced gridline
        ee = b['e']
        for k in range(1, N + 1):
            for d, ln, sgn, xyz in [('x', j, sg_, (ic * sx + sg_ * ee, j * sy, k * H)) for j in (0, jc, ny) for sg_ in (-1, 1)] + \
                                   [('y', i, sg_, (i * sx, jc * sy + sg_ * ee, k * H)) for i in (0, ic, nx) for sg_ in (-1, 1)]:
                t = newtag(); ops.node(t, *xyz); R.nodes[t] = xyz; R.links[(d, ln, sgn, k)] = t
    if b.get('lay') == 'm' and b.get('c3b') == 'ebf':    # Masoud's E2: link-end nodes on gridline C only
        for k in range(1, N + 1):
            for sg_ in (-1, 1):
                xyz = (ic * sx + sg_ * b['e'], jc * sy, k * H)
                t = newtag(); ops.node(t, *xyz); R.nodes[t] = xyz; R.links[('x', jc, sg_, k)] = t
    # transforms
    ops.geomTransf('Linear', 1, 1.0, 0.0, 0.0)   # columns
    ops.geomTransf('Linear', 2, 0.0, 0.0, 1.0)   # beams
    ops.geomTransf('Linear', 3, 0.0, 1.0, 0.0)   # columns with strong axis along Y (ORIENT 'checker')
    mtag = [100]
    def emat(k):
        mtag[0] += 1; ops.uniaxialMaterial('Elastic', mtag[0], k); return mtag[0]
    def brace_mat(sec, Lb, line=None):
        """nonlinear brace (stress-strain): tension yield at RyFy = 460 MPa; compression peak at the S16 buckling
        stress with phi = 1 and RyFy, dropping to 30 % of it (post-buckling) over 4x the buckling strain.
        Tension-only braces (TONLY) carry ~1 % of that in compression."""
        s = SEC[sec]; fye = 460.0
        lam = Lb / s['r'] * math.sqrt(fye / (math.pi ** 2 * E_S))
        fcr = fye * (1 + lam ** 2.68) ** (-1 / 1.34)
        if key in TONLY and (line is None or ton_line(key, line)): fcr = 0.01 * fcr
        mtag[0] += 1; ec, et = fcr / E_S, fye / E_S
        ops.uniaxialMaterial('Hysteretic', mtag[0], fye, et, fye * 1.01, 20 * et, fye * 1.02, 100 * et,
                             -fcr, -ec, -0.3 * fcr, -5 * ec, -0.3 * fcr, -100 * ec, 1.0, 1.0, 0.0, 0.0, 0.0)
        return mtag[0]
    def elastic(n1, n2, sec, kind, transf, w=None, rel=None):
        s = SEC[sec]; t = newtag()
        # transf 1: column, strong-axis bending in the X-Z plane; 3: column, strong axis in Y-Z; 2: beams
        ops.element('elasticBeamColumn', t, n1, n2, s['A'], s['E'], s['G'], s['J'], s['Ix'], s['Iy'], transf, *(rel or []))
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
    def beam(p, q, sec, kind, kth, w, rel=None):
        """beam between registry nodes p,q; kth None = rigid; axis by direction."""
        n1, n2 = R.grid[p], R.grid[q]
        axis = 4 if abs(R.nodes[n1][0] - R.nodes[n2][0]) > 1 else 3
        if kth is not None:
            n1 = spring_end(n1, axis, kth); n2 = spring_end(n2, axis, kth)
        e = elastic(n1, n2, sec, kind, 2, w, rel); e['ends'] = (R.grid[p], R.grid[q]); return e
    # columns
    for k in range(1, N + 1):
        for i in range(nx + 1):
            for j in range(ny + 1):
                if removed and k == 1 and (i, j) == (ic, jc):
                    continue
                sec = col_section(key, k, i, j, b)
                e = elastic(R.grid[(i * hx, j, k - 1)], R.grid[(i * hx, j, k)], sec, 'col', 1 if strong_x(key, i, j) else 3)
                e['grid'] = (i, j, k); e['sx'] = strong_x(key, i, j)
                if (i, j, k) == (ic, jc, 1): e['kind'] = 'spec'
    # floors
    kPa = 1e-3
    for k in range(1, N + 1):
        roof = k == N
        q = {'D': (ld['Droof'] if roof else ld['D']) * kPa, 'L': 0.0 if roof else ld['L'] * kPa, 'S': ld['S'] * kPa if roof else 0.0}
        sysn = b['sys']
        if sysn in ('braced', 'mf'):
            sg0 = GIRDSEC.get(key, 'W410x46') if sysn == 'braced' else 'W410x60'
            sg = comp_sec(sysn, sg0)
            if sysn == 'mf' and conn != 1.0:  # conn scales the (composite) girder I for the sweep
                base = sg
                sg = base + 'f%.2f' % conn
                SEC[sg] = dict(SEC[base], Ix=SEC[base]['Ix'] * conn)
            kgir = None if sysn == 'mf' else conn * E_S * SEC[sg0]['Ix'] / sx  # shear-tab spring on bare steel
            kinf = 1e6
            # girders along X on every gridline j (split at midspan nodes)
            ybays = {(p0[0], min(p0[1], p1[1])): brace_line(b, p0, p1) for (p0, p1) in brace_bays(key, b) if p0[0] == p1[0]}
            xbays = {}
            for (p0, p1) in brace_bays(key, b):
                if p0[1] == p1[1]:
                    xbays[(min(p0[0], p1[0]), p0[1])] = brace_line(b, p0, p1)
            for j in range(ny + 1):
                for i2 in range(nx * 2):
                    p, qn = (i2, j, k), (i2 + 1, j, k)
                    rigid_end = None
                    # spring only at column ends
                    n1, n2 = R.grid[p], R.grid[qn]
                    e_k = []
                    a = n1; c = n2
                    lk = (b.get('lay') == 'ebf' and j in (0, jc, ny) or b.get('lay') == 'm' and b.get('c3b') == 'ebf'
                          and j == jc) and i2 in (2 * ic - 1, 2 * ic)
                    if kgir is not None and i2 % 2 == 0 and not (lk and i2 == 2 * ic): a = spring_end(n1, 4, kgir)
                    if kgir is not None and i2 % 2 == 1 and not (lk and i2 == 2 * ic - 1): c = spring_end(n2, 4, kgir)
                    sgx = sg
                    if key in GIRDER_C3 and j == ny // 2 and nx - 2 <= i2 < nx + 2:
                        sgx = GIRDER_C3[key]     # capacity-designed chevron beam (bare steel)
                    bay = (i2 // 2, j)
                    if key in BRBEAM and bay in xbays:
                        sgx = BRBEAM[key].get((xbays[bay], k), sgx)
                    lat_x = key not in MFLINES or j in MFLINES[key]['X']
                    if sysn == 'mf' and ('X', k) in BEAMSEC.get(key, {}):
                        sgx = comp_sec('mf', BEAMSEC[key][('X', k)])
                    if sysn == 'mf' and lat_x and ('X', k) in MFBEAMSEC.get(key, {}):
                        sgx = comp_sec('mf', MFBEAMSEC[key][('X', k)])
                    rel = None
                    if sysn == 'mf' and not lat_x:     # gravity line: shear tabs (2 EI/L) at the column ends
                        kg = 2.0 * E_S * SEC[SEC[sgx].get('bare', sgx)]['Ix'] / bxs[i2 // 2]
                        if i2 % 2 == 0: a = spring_end(n1, 4, kg)
                        else: c = spring_end(n2, 4, kg)
                    elif sysn == 'mf':   # pin the end that meets a column's weak axis ('alt': webs stay moment-connected)
                        ci = i2 // 2 if i2 % 2 == 0 else (i2 + 1) // 2
                        if (not strong_x(key, ci, j) and ORIENT.get(key) != 'alt') or (ci, j) in GRAVCOL.get(key, ()):
                            rel = ['-releasey', 1 if i2 % 2 == 0 else 2]
                    if lk:   # split: link (C3 to link node, rigid at C3) + beam outside the link
                        ln = R.links[('x', j, -1 if i2 == 2 * ic - 1 else 1, k)]
                        if i2 == 2 * ic - 1:
                            e = elastic(a, ln, sgx, 'girder', 2, {}); e['ends'] = (n1, ln)
                            e2 = elastic(ln, c, sgx, 'link', 2, {}); e2['ends'] = (ln, n2)
                        else:
                            e2 = elastic(a, ln, sgx, 'link', 2, {}); e2['ends'] = (n1, ln)
                            e = elastic(ln, c, sgx, 'girder', 2, {}); e['ends'] = (ln, n2)
                        for x in (e, e2):
                            x.update(half=True, bay=bay, gj=j, k=k, line=xbays[bay])
                        continue
                    e = elastic(a, c, sgx, 'girder', 2, {}, rel); e['ends'] = (n1, n2); e['half'] = True
                    e['bay'] = bay; e['gj'] = j; e['k'] = k; e['lat'] = lat_x
                    if b.get('lay') and bay in xbays: e['line'] = xbays[bay]
            # Y beams every 3 m: gridlines (connect columns) and midlines (pinned infill)
            for i2 in range(nx * 2 + 1):
                trib = (X2[min(i2 + 1, nx * 2)] - X2[max(i2 - 1, 0)]) / 2.0
                w = {c: q[c] * trib for c in q}
                on_grid = i2 % 2 == 0
                sb = sg if (sysn == 'mf' and on_grid) else comp_sec(sysn, INFILL.get(key, 'W310x33'))
                if sysn == 'mf' and on_grid and ('Y', k) in BEAMSEC.get(key, {}):
                    sb = comp_sec('mf', BEAMSEC[key][('Y', k)])
                for j in range(ny):
                    rel = None
                    if b.get('lay') and on_grid and (i2 // 2, j) in ybays:
                        sby = BRBEAM.get(key, {}).get((ybays[(i2 // 2, j)], k), INFILL.get(key, 'W310x33'))
                        sby = comp_sec(sysn, sby)
                        if b['lay'] == 'ebf' and j in (jc - 1, jc):   # split at the link node
                            kb = conn * E_S * SEC[SEC[sby].get('bare', sby)]['Ix'] / sy
                            ln = R.links[('y', i2 // 2, -1 if j == jc - 1 else 1, k)]
                            nfar = R.grid[(i2, j if j == jc - 1 else j + 1, k)]; nc3 = R.grid[(i2, jc, k)]
                            fs = spring_end(nfar, 3, kb)
                            if j == jc - 1:
                                e = elastic(fs, ln, sby, 'beam', 2, w); e['ends'] = (nfar, ln)
                                e2 = elastic(ln, nc3, sby, 'link', 2, w); e2['ends'] = (ln, nc3)
                            else:
                                e2 = elastic(nc3, ln, sby, 'link', 2, w); e2['ends'] = (nc3, ln)
                                e = elastic(ln, fs, sby, 'beam', 2, w); e['ends'] = (ln, nfar)
                            for x in (e, e2):
                                x.update(gi=i2, k=k, jj=j, line=ybays[(i2 // 2, j)])
                            continue
                        e = beam((i2, j, k), (i2, j + 1, k), sby, 'beam', conn * E_S * SEC[SEC[sby].get('bare', sby)]['Ix'] / sy, w)
                        e.update(gi=i2, k=k, jj=j, line=ybays[(i2 // 2, j)])
                        continue
                    sbu = sb; lat_y = True
                    if on_grid:
                        kb = None if sysn == 'mf' else conn * E_S * SEC[SEC[sb].get('bare', sb)]['Ix'] / sy
                        kind = 'beam'
                        if sysn == 'mf':
                            lat_y = key not in MFLINES or (i2 // 2) in MFLINES[key]['Y']
                            if lat_y and ('Y', k) in MFBEAMSEC.get(key, {}):
                                sbu = comp_sec('mf', MFBEAMSEC[key][('Y', k)])
                            if not lat_y:   # gravity line: shear tabs, 2 EI/L
                                kb = 2.0 * E_S * SEC[SEC[sbu].get('bare', sbu)]['Ix'] / bys[j]
                            pin = [n for n, jj in ((1, j), (2, j + 1)) if strong_x(key, i2 // 2, jj)
                                   or (i2 // 2, jj) in GRAVCOL.get(key, ())]
                            if pin and ORIENT.get(key) == 'checker':
                                rel = ['-releasey', 3 if len(pin) == 2 else pin[0]]
                    else:
                        kb = kinf; kind = 'infill'
                    e = beam((i2, j, k), (i2, j + 1, k), sbu, kind, kb, w, rel)
                    e['gi'] = i2; e['k'] = k; e['jj'] = j
                    if on_grid and sysn == 'mf': e['lat'] = lat_y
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
    # braces / walls (chevron for steel, X for timber walls) in perimeter bays, all storeys
    for (p0, p1) in brace_bays(key, b):
        for k in range(1, N + 1):
            # optional: the braces on C3's line start at storey c3kmin (storeys below left open beside C3)
            if b.get('c3kmin', 1) > k and b['mat'] == 'steel' and p0[1] == p1[1] == b['ny'] // 2 and b.get('c3b') not in (None, 'none'):
                continue
            if b['mat'] == 'steel':
                sec = brace_sec(key, b, p0, p1, k)
                # chevron: from bottom corners to midspan node at top (girder midspan exists only in X)
                (i0, j0), (i1, j1) = p0, p1
                if b.get('lay'):
                    ln_ = brace_line(b, p0, p1)
                    def gnode(i, j, kk):
                        return R.grid[(i * 2, j, kk)]
                    if b['lay'] == 'm':      # Masoud's layouts
                        c3b = b['c3b']; G_ = gnode
                        if ln_ == 'py' or (ln_ == 'cx' and c3b == 'X_end'):
                            pairs_ = [(G_(i0, j0, k - 1), G_(i1, j1, k)), (G_(i1, j1, k - 1), G_(i0, j0, k))]
                        elif ln_ == 'px' or c3b == 'chevron':
                            top = R.grid[(i0 * 2 + 1, j0, k)]
                            pairs_ = [(G_(i0, j0, k - 1), top), (G_(i1, j1, k - 1), top)]
                        elif c3b == 'V':
                            bot = R.grid[(i0 * 2 + 1, j0, k - 1)]
                            pairs_ = [(bot, G_(i0, j0, k)), (bot, G_(i1, j1, k))]
                        elif c3b == 'diag_rev':   # reversed diagonals: from C3's column line at the bottom of each storey up to the outer column
                            io = i0 if i1 == ic else i1
                            pairs_ = [(G_(ic, jc, k - 1), G_(io, j0, k))]
                        else:                # diagonals into C3's top (diag, diag_ten) or into the link ends (ebf)
                            io = i0 if i1 == ic else i1
                            topn = G_(ic, jc, k) if c3b != 'ebf' else R.links[('x', jc, -1 if io < ic else 1, k)]
                            pairs_ = [(G_(io, j0, k - 1), topn)]
                    elif b['lay'] == 'xend':
                        pairs_ = [(gnode(i0, j0, k - 1), gnode(i1, j1, k)), (gnode(i1, j1, k - 1), gnode(i0, j0, k))]
                    else:
                        xdir = j0 == j1
                        mid = (ic, j0) if xdir else (i0, jc)
                        outer = p0 if p1 == mid else p1
                        if b['lay'] == 'c3v':
                            topn = gnode(mid[0], mid[1], k)
                        else:
                            sg_ = -1 if (outer[0] < ic if xdir else outer[1] < jc) else 1
                            topn = R.links[('x', j0, sg_, k) if xdir else ('y', i0, sg_, k)]
                        pairs_ = [(gnode(outer[0], outer[1], k - 1), topn)]
                    for ib, (na, nb) in enumerate(pairs_):
                        xdir = j0 == j1
                        bid = (ln_, j0 if xdir else i0, min(i0, i1) if xdir else min(j0, j1), k, ib)
                        t = newtag()       # consumed even when skipped, so element tags stay the same between runs
                        if bid in BRSKIP.get(key, ()):
                            continue
                        Lb_ = math.dist(R.nodes[na], R.nodes[nb])
                        mt = brace_mat(sec, Lb_, ln_) if nlbr else emat(E_S)
                        ops.element('truss', t, na, nb, SEC[sec]['A'], mt)
                        R.elems.append(dict(tag=t, kind='brace', sec=sec, n1=na, n2=nb, L=Lb_, w={}, line=ln_, k=k, bid=bid))
                    continue
                if b.get('c3b') == 'V' and brace_line(b, p0, p1) == 'c':   # V: bottom midspan to top corners
                    top = None
                    bots = [(R.grid[(i0 * 2 + 1, j0, k - 1)], R.grid[(i0 * 2, j0, k)]), (R.grid[(i0 * 2 + 1, j0, k - 1)], R.grid[(i1 * 2, j1, k)])]
                elif j0 == j1:   # bay along X: use midspan node
                    top = R.grid[(i0 * 2 + 1, j0, k)]
                    bots = [R.grid[(i0 * 2, j0, k - 1)], R.grid[(i1 * 2, j1, k - 1)]]
                else:          # bay along Y: X-brace diagonals
                    top = None
                    bots = [(R.grid[(i0 * 2, j0, k - 1)], R.grid[(i1 * 2, j1, k)]), (R.grid[(i1 * 2, j1, k - 1)], R.grid[(i0 * 2, j0, k)])]
                mt = brace_mat(sec, math.dist(R.nodes[bots[0][0] if not top else bots[0]], R.nodes[bots[0][1] if not top else top])) if nlbr else emat(E_S)
                if top:
                    pairs = [(bn, top) for bn in bots]
                else:
                    pairs = bots
                for (na, nb) in pairs:
                    t = newtag(); ops.element('truss', t, na, nb, SEC[sec]['A'], mt)
                    R.elems.append(dict(tag=t, kind='brace', sec=sec, n1=na, n2=nb, L=math.dist(R.nodes[na], R.nodes[nb]), w={},
                                        line=brace_line(b, p0, p1), k=k))
            else:
                hx_ = 1
                (i0, j0), (i1, j1) = p0, p1
                mt = emat(E_S)
                for (na, nb) in [(R.grid[(i0, j0, k - 1)], R.grid[(i1, j1, k)]), (R.grid[(i1, j1, k - 1)], R.grid[(i0, j0, k)])]:
                    t = newtag(); ops.element('truss', t, na, nb, SEC['WALL_EQ']['A'], mt)
                    R.elems.append(dict(tag=t, kind='wall', sec='WALL_EQ', n1=na, n2=nb, L=math.dist(R.nodes[na], R.nodes[nb]), w={}))
    # rigid diaphragms
    for k in range(1, N + 1):
        m = newtag(); xyz = (X2[-1] / 2, Yg[-1] / 2 + 1.0, k * H)
        ops.node(m, *xyz); ops.fix(m, 0, 0, 1, 1, 1, 0)
        slaves = [R.grid[(i2, j, k)] for i2 in range(nx * hx + 1) for j in range(ny + 1)] + \
                 [t for (d, ln, sg_, kk), t in R.links.items() if kk == k]
        ops.rigidDiaphragm(3, m, *slaves); R.masters[k] = m
    # column self-weight (N) at each column top
    R.colw = 1.0 if steel else 0.73  # N/mm
    if cases is not None:
        apply_loads(R, cases)
    return R


def plan_dims(b):
    """total plan dimensions (mm): (along X, along Y)"""
    return sum(b.get('bx', [b['sx']] * b['nx'])), sum(b.get('by', [b['sy']] * b['ny']))


def col_trib(b, i, j):
    """tributary area of column (i, j), m2 per storey, from the actual bay widths"""
    bxs = b.get('bx', [b['sx']] * b['nx']); bys = b.get('by', [b['sy']] * b['ny'])
    wx = ((bxs[i - 1] if i > 0 else 0.0) + (bxs[i] if i < b['nx'] else 0.0)) / 2.0
    wy = ((bys[j - 1] if j > 0 else 0.0) + (bys[j] if j < b['ny'] else 0.0)) / 2.0
    return wx * wy / 1e6


def wind_forces(R):
    """NBC 2020 static wind, Winnipeg q50 = 0.45 kPa, Cg = 2.0, Cp net 1.3; returns storey forces (N)."""
    q = SITE.get(R.key, {}).get('q50', 0.45) * 1e-3; Bw = sum(R.b.get('by', [R.b['sy']] * R.b['ny']))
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
            if e['kind'] in ('col', 'spec'):
                ops.load(e['n2'], 0, 0, -f['D'] * R.colw * e['L'], 0, 0, 0)
    if f.get('W'):
        for k, Fk in wind_forces(R).items():
            ops.load(R.masters[k], f['W'] * Fk, 0, 0, 0, 0, 0)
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

# 2026-12-14: one Vancouver hazard for every design - Masoud's latest (NBC 2020, his S2E set 'VAN20'); the braced
# Vancouver cases (his S1E included) had still carried the NBC 2015 placeholder spectrum ('VAN').
for _k, _b in BUILD.items():
    if _b.get('site') == 'VAN':
        _b['site'] = 'VAN20'

# 2026-12-14: gravity-governed options (C3 W310x97 at about 100 % under a gravity-principal combination)
BUILD['MFP_G11'] = dict(BUILD['MFP_66'], N=11); MFLINES['MFP_G11'] = MFLINES['MFP_66']; LOADS['MFP_G11'] = dict(LOADS['MFP_66']); CONN['MFP_G11'] = CONN['MFP_66']
BUILD['MFC_G13'] = dict(BUILD['MFC_66'], N=13); MFLINES['MFC_G13'] = MFLINES['MFC_66']; LOADS['MFC_G13'] = dict(LOADS['MFC_66']); CONN['MFC_G13'] = CONN['MFC_66']
BUILD['M_S01_11'] = dict(BUILD['M_S01'], N=11)
BUILD['M_S1W_G65'] = dict(BUILD['M_S1W'], sx=6500.0, sy=6500.0)
BUILD['M_S1V_G72'] = dict(BUILD['M_S1V'], sx=7200.0, sy=7200.0)
for _k in ('M_S01_11', 'M_S1W_G65', 'M_S1V_G72'):
    LOADS[_k] = dict(LOADS['S01']); CONN[_k] = CONN['S01']

# 2026-12-14: options to bring W2 (tension-only diagonals into C3's top) within capacity
for _k, _over in (('M_W2_10', dict(N=10)), ('M_W2_11', dict(N=11)), ('M_W2_65', dict(bx=[6000., 5000., 5000., 6000.], by=[6000., 5000., 5000., 6000.])),
                  ('M_W2_K3', dict(c3kmin=3)), ('M_W2_K5', dict(c3kmin=5))):
    BUILD[_k] = dict(BUILD['M_W2'], **_over); LOADS[_k] = dict(LOADS['M_W2']); CONN[_k] = CONN['M_W2']
for _k in ('M_W2_10', 'M_W2_11', 'M_W2_65', 'M_W2_K3', 'M_W2_K5'):
    TONLY.add(_k); TONLY_LINES[_k] = {'cx'}           # same tension-only diagonals as M_W2
for _k, _over in (('M_W2_10K2', dict(N=10, c3kmin=2)), ('M_W2_10K3', dict(N=10, c3kmin=3))):
    BUILD[_k] = dict(BUILD['M_W2'], **_over); LOADS[_k] = dict(LOADS['M_W2']); CONN[_k] = CONN['M_W2']; TONLY.add(_k); TONLY_LINES[_k] = {'cx'}

# 2026-12-14: moment frames between MF6_WPG and MFC_65 (stiffness ratio ~0.2 with higher C3 utilization)
for _k, _over in (('MFC_6555', dict(bx=[6000., 5500., 5500., 6000.], by=[6000., 5500., 5500., 6000.])),
                  ('MFC_6555_7', dict(N=7, bx=[6000., 5500., 5500., 6000.], by=[6000., 5500., 5500., 6000.])),
                  ('MFC_66_7', dict(N=7)), ('MFC_66_8', dict(N=8))):
    BUILD[_k] = dict(BUILD['MFC_66'], **_over); MFLINES[_k] = MFLINES['MFC_66']; LOADS[_k] = dict(LOADS['MFC_66']); CONN[_k] = CONN['MFC_66']
    if 'MFC_66' in ORIENT: ORIENT[_k] = ORIENT['MFC_66']

# 2026-12-15: W2/S0 redesign target — stiffness ratio ~0.2 and start-of-fire load ~0.6 Cu: tension-compression diagonals
# into C3's top (their wind forces cancel at C3), starting at a higher storey so they shed less gravity
for _k, _over in (('M_E1W_K3', dict(c3kmin=3)), ('M_E1W_K4', dict(c3kmin=4)), ('M_E1W_K5', dict(c3kmin=5))):
    BUILD[_k] = dict(BUILD['M_E1W'], **_over); LOADS[_k] = dict(LOADS['M_E1W']); CONN[_k] = CONN['M_E1W']
for _k, _over in (('M_E1W_K3_65', dict(c3kmin=3, sx=6500.0, sy=6500.0)), ('M_E1W_K3_14', dict(c3kmin=3, N=14)),
                  ('M_E1W_K2_65', dict(c3kmin=2, sx=6500.0, sy=6500.0))):
    BUILD[_k] = dict(BUILD['M_E1W'], **_over); LOADS[_k] = dict(LOADS['M_E1W']); CONN[_k] = CONN['M_E1W']
for _k, _s in (('M_E1W_K3_67', 6700.0), ('M_E1W_K3_68', 6800.0)):
    BUILD[_k] = dict(BUILD['M_E1W'], c3kmin=3, sx=_s, sy=_s); LOADS[_k] = dict(LOADS['M_E1W']); CONN[_k] = CONN['M_E1W']

# 2026-12-15: full-height braces (no storey left open): reversed tension-compression diagonals, from C3's line at each
# floor up to the outer column one floor higher; storey 1's pair starts at C3's base (foundation), so C3's top is
# restrained only by the storey-2 pair
for _k, _s in (('M_E1R', 6000.0), ('M_E1R_67', 6700.0), ('M_E1R_70', 7000.0)):
    BUILD[_k] = dict(BUILD['M_E1W'], c3b='diag_rev', sx=_s, sy=_s, masoud='E1W'); LOADS[_k] = dict(LOADS['M_E1W']); CONN[_k] = CONN['M_E1W']
for _k, _s, _n in (('M_E1R_70_9', 7000.0, 9), ('M_E1R_75_8', 7500.0, 8), ('M_E1R_70_10', 7000.0, 10)):
    BUILD[_k] = dict(BUILD['M_E1W'], c3b='diag_rev', sx=_s, sy=_s, N=_n, masoud='E1W'); LOADS[_k] = dict(LOADS['M_E1W']); CONN[_k] = CONN['M_E1W']
for _k, _s, _n in (('M_E1R_75_7', 7500.0, 7), ('M_E1R_70_8', 7000.0, 8)):
    BUILD[_k] = dict(BUILD['M_E1W'], c3b='diag_rev', sx=_s, sy=_s, N=_n, masoud='E1W'); LOADS[_k] = dict(LOADS['M_E1W']); CONN[_k] = CONN['M_E1W']
for _k, _s, _n in (('M_E1R_73_7', 7300.0, 7), ('M_E1R_72_7', 7200.0, 7)):
    BUILD[_k] = dict(BUILD['M_E1W'], c3b='diag_rev', sx=_s, sy=_s, N=_n, masoud='E1W'); LOADS[_k] = dict(LOADS['M_E1W']); CONN[_k] = CONN['M_E1W']
