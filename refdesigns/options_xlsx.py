"""Excel workbook of every option so far (ours + Masoud's).   python options_xlsx.py /tmp/hd.json out.xlsx"""
import json, re, sys, html as H, os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import model
from masoud_map import label

hd = json.load(open(sys.argv[1])); OUTF = sys.argv[2]
D = json.load(open('out/designs.json'))
KPS_S, KPS_T, KPS_TM = 654.4, 260.0, 242.5          # EA/L: W310x97; our glulam (3.5 m); Masoud's glulam (3.81 m model)
CU_S, CU_T, CU_TM = 3484.0, 1600.0, 1542.0

# scenario / status text from the tool's options table
TXT = json.load(open('out/option_text.json')) if os.path.exists('out/option_text.json') else {}   # scenario / status text (frozen from the tool's old table)

rows = []


def bays(b):
    if b.get('bx'): return '-'.join(f'{x / 1000:g}' for x in b['bx']) + ' m'
    return f"{b.get('nx', 4)} × {b.get('sx', 6000) / 1000:g} m"


def fire_lin(e):
    r = [x for x in e['fire'] if x.get('spring') == 'linear'][0]; h = r['hist']
    m = max(h, key=lambda x: x['F']); f = r.get('fail')
    end = f"{f['t']:.0f} min" if f else '> 180 min'
    return m['F'], (m['t'] if m['F'] > h[0]['F'] * 1.001 else 0), end


NEW = {'M_E1R_73_7': ('7 storeys, 7.3 m bays; full-height tension-compression diagonals on C3’s line, reversed: from C3’s line at each floor up to the outer column one floor higher (no storey left open)', 'RECOMMENDED full-height braced redesign: stiffness ratio 0.21, start of fire 0.60, C3 0.98 (gravity-governed)'),
       'M_E1R_72_7': ('same, 7.2 m bays', 'full-height option: stiffness ratio 0.21, start of fire 0.59, C3 0.95'),
       'M_E1R': ('12 storeys, 6 m bays, full-height reversed diagonals', 'tuning run'), 'M_E1R_67': ('12 storeys, 6.7 m bays, reversed diagonals', 'tuning run'),
       'M_E1R_70': ('12 storeys, 7 m bays, reversed diagonals', 'tuning run'), 'M_E1R_70_9': ('9 storeys, 7 m bays, reversed diagonals', 'tuning run'),
       'M_E1R_75_8': ('8 storeys, 7.5 m bays, reversed diagonals', 'tuning run'), 'M_E1R_70_10': ('10 storeys, 7 m bays, reversed diagonals', 'tuning run'),
       'M_E1R_75_7': ('7 storeys, 7.5 m bays, reversed diagonals', 'tuning run'), 'M_E1R_70_8': ('8 storeys, 7 m bays, reversed diagonals', 'tuning run'),
'M_E1W_K3_67': ('W2/S0 redesign: 12 storeys, 6.7 m bays, tension-compression diagonals into C3’s top from storey 3 up (their wind forces cancel at C3)', 'braced redesign with the C3-line diagonals starting at storey 3 (break in the braces): stiffness ratio 0.19, start of fire 0.59, C3 0.94'),
       'M_E1W_K3_68': ('same, 6.8 m bays', 'W2/S0 redesign: stiffness ratio 0.19, start of fire 0.59, C3 0.96'),
       'M_E1W_K3_65': ('same, 6.5 m bays', 'W2/S0 redesign tuning: start of fire 0.56'),
       'M_E1W_K3': ('12 storeys, 6 m bays, tension-compression diagonals into C3’s top from storey 3 up', 'stiffness ratio 0.19, start of fire 0.50'),
       'M_E1W_K4': ('same, diagonals from storey 4 up', 'stiffness ratio 0.15, start of fire 0.54'),
       'M_E1W_K5': ('same, diagonals from storey 5 up', 'stiffness ratio 0.12, start of fire 0.57'),
       'M_E1W_K3_14': ('14 storeys, diagonals from storey 3 up', 'tuning run'),
       'M_E1W_K2_65': ('6.5 m bays, diagonals from storey 2 up', 'tuning run'),
'MFC_6555': ('central MRFs through C3, 6-5.5-5.5-6 m bays, 6 storeys', 'between MF6_WPG and MFC_65'),
       'MFC_6555_7': ('central MRFs through C3, 6-5.5-5.5-6 m bays, 7 storeys', 'between MF6_WPG and MFC_65'),
       'MFC_66_7': ('central MRFs through C3, 6 m bays, 7 storeys', 'RECOMMENDED in-between moment frame: stiffness ratio 0.21, C3 0.80, start of fire 0.31'),
       'MFC_66_8': ('central MRFs through C3, 6 m bays, 8 storeys', 'between MF6_WPG and MFC_65: stiffness ratio 0.25, C3 0.82'),
'M_W2_10': ('W2 at 10 storeys (same tension-only diagonals into C3’s top)', 'W2 fix: drop to 10 storeys'),
       'M_W2_11': ('W2 at 11 storeys', 'W2 fix attempt: 11 storeys still over'),
       'M_W2_65': ('W2 with 6-5-5-6 m bays (5 m beside C3)', 'W2 fix: smaller bays beside C3; stiffness ratio doubles'),
       'M_W2_K3': ('W2 with the C3-line diagonals from storey 3 up', 'W2 fix attempt: still over at 12 storeys'),
       'M_W2_K5': ('W2 with the C3-line diagonals from storey 5 up', 'W2 fix attempt: still over at 12 storeys'),
       'M_W2_10K2': ('W2 at 10 storeys, C3-line diagonals from storey 2 up (storey 1 beside C3 open)', 'RECOMMENDED W2 fix: stiffness ratio 0.24 (Masoud’s W2 0.23), C3 0.96'),
       'M_W2_10K3': ('W2 at 10 storeys, C3-line diagonals from storey 3 up', 'W2 fix: stiffness ratio 0.18, C3 0.93'),
'M_S01_6': ('perimeter bracing only, 6 storeys (braced twin of MFP_66)', 'meets code; pairs with MFP_66'),
       'M_S1W_6': ('chevrons beside C3, 6 storeys (braced twin of MFC_66)', 'meets code'),
       'MFP_G11': ('perimeter MRFs, C3 on shear tabs, 11 storeys — gravity-target option', 'C3 at 0.99 but wind+gravity governs (gravity alone 0.91): wind bending from drift always adds ~0.1'),
       'MFC_G13': ('central MRFs through C3, 13 storeys — gravity-target option', 'not converged; C3 in the MRF sheds gravity to the stiff frame and is wind-governed — not usable'),
       'M_S01_11': ('perimeter bracing only, 11 storeys — gravity-target option', ''),
       'M_S1W_G65': ('chevrons beside C3, 6.5 m bays — gravity-target option', ''),
       'M_S1V_G72': ('V braces into C3’s top, 7.2 m bays — gravity-target option', '')}


def grp_steel(k):
    b = model.BUILD[k]
    if b['sys'] == 'mf': return 'Steel moment frame'
    if b.get('c3b') in ('none', 'X_end') or k.startswith('M_S01') or k == 'M_W1': return 'Steel braced — low restraint'
    return 'Steel braced — high restraint'


for k, e in D.items():
    if k == 'steel_T': continue
    b = model.BUILD[k]
    Fm, tp, end = fire_lin(e)
    t = TXT.get(k, {}); n = NEW.get(k, ('', ''))
    gl = e['C3']['loads'].get('1.25D+1.5L+1.0S', {}).get('ratio')
    gov = re.sub(r'^C\w*\s+', '', e['C3']['gov'].get('combo', '')); gov = re.sub(r'\s+[+-][XY]$', '', gov)
    rows.append(dict(case=k, by='Ours', grp=grp_steel(k), site={'WPG': 'Winnipeg'}.get(b['site'], 'Vancouver'),
                     scen=t.get('scen') or n[0], N=b['N'], bays=bays(b), gyp=2 if b['N'] >= 10 else 1,
                     sec='W310×97' + (' (designed W310×107)' if k.endswith('_107') else ''), K=e['Kc3'], KPS=KPS_S,
                     eta=e['C3']['ratio'], gov=gov, grav=gl, P0=e['P0'], Cu=CU_S, Fmax=Fm, tpk=tp, end=end,
                     status=(t.get('status') or n[1] or ('meets NBC 2020 / S16-24' if e['converged'] and e['C3']['ratio'] <= 1.0 else ''))))
    rows[-1]['conv'] = e['converged']
    if not e['converged']: rows[-1]['status'] = (rows[-1]['status'] + '; design not converged').strip('; ')
    if e['C3']['ratio'] > 1.0 and 'over' not in rows[-1]['status']: rows[-1]['status'] = f"C3 over capacity ({e['C3']['ratio']:.2f}); " + rows[-1]['status']

# heated braces into C3 (M_S1V)
if os.path.exists('out/firebrace_M_S1V.json'):
    fb = json.load(open('out/firebrace_M_S1V.json')); e = D['M_S1V']
    for tag, nm, sc in (('protected', 'M_S1V_BF', 'M_S1V with the two storey-1 braces into C3’s top heated (protected like C3)'),
                        ('unprotected', 'M_S1V_BFu', 'same, braces unprotected (sensitivity)')):
        s = fb[tag]['summary']; f = s['fail']
        rows.append(dict(case=nm, by='Ours', grp='Steel braced — high restraint', site='Winnipeg', scen=sc, N=12, bays='4 × 6 m', gyp=2,
                         sec='W310×97', K=fb[tag]['K_all'], KPS=KPS_S, eta=e['C3']['ratio'], gov='1.25D+1.5L+0.4W',
                         grav=e['C3']['loads']['1.25D+1.5L+1.0S']['ratio'], P0=fb[tag]['hist'][0]['F'], Cu=CU_S, Fmax=s['Fmax'], tpk=s['t_peak'],
                         end=(f"{f['t']:.0f} min" if f else '> 180 min'),
                         status=f"restraint falls to K = {fb[tag]['K_rest']} kN/mm after the heated braces buckle; load comes back to C3 when they do"))

# timber (ours)
TSC = {'P': 'glulam chevrons in the middle half of each facade', 'C': 'perimeter chevrons + chevrons in the two bays beside C3',
       'C2': 'perimeter chevrons + chevrons beside C3 from storey 2 up', 'D': 'perimeter chevrons + one diagonal per bay beside C3 into C3’s column line',
       'R': 'perimeter chevrons + full-height reversed diagonals beside C3 (from C3’s line at each floor up to the outer column one floor higher)',
       'D2': 'perimeter chevrons + diagonals into C3’s column line from storey 2 up', 'D3': 'perimeter chevrons + diagonals into C3’s column line from storey 3 up (storeys 1–2 beside C3 open)'}
for f in sorted(os.listdir('out')):
    m = re.match(r'timber_(T[AB]\d.*|TAV_.*|T2R_.*|T2V_.*)\.json$', f)
    if not m or f.startswith('timber_TB_'): continue
    k = m.group(1); r = json.load(open('out/' + f)); c = r['C3']; fi = r.get('fire') or {}
    lay = r['layout']; N = r['storeys']; bay = r['bay']
    end = (f"{fi['fail']['t']:.0f} min" if fi.get('fail') else '> 180 min') if fi else 'fire not run'
    st = []
    if not r['converged']: st.append('design not converged')
    if c['ratio'] > 1.0: st.append(f"C3 over capacity ({c['ratio']:.2f}) — superseded")
    if k == 'TAV_R_5400_6000': st.insert(0, 'your earlier timber pick (glulam diagonals beside C3); rerun with the 3.81 m first storey — C3 is now below 100 % because the longer C3 has less capacity')
    elif k.startswith('TAV_R'): st.insert(0, 'full-height timber tuning run')
    if k == 'T2V_D8_3900_6000': st.insert(0, 'RECOMMENDED T2 redesign: 6 m bays with only the bays beside C3 at 3.9 m; stiffness ratio 0.22, C3 0.92; drift h/551; 41.9 m within the 42 m EMTC limit; level-7 diaphragm transfer 1,154 kN factored = 18 kN/m (CLT spline/collector to be designed); braced-bay columns 365×836, up to 55 dowels per brace end')
    elif k == 'T2V_D9_3900_6000': st.insert(0, 'alternative T2 redesign with 6 m bays: stiffness ratio 0.18, C3 0.97')
    elif k.startswith('T2V_'): st.insert(0, 'T2 redesign tuning run (unequal bays)')
    elif k.startswith('T2R_'): st.insert(0, 'SUPERSEDED by T2V: 3.5–3.9 m bays everywhere are unrealistic for a glulam beam + CLT floor')
    if k == 'T2R_D4_3900_unused': st.insert(0, 'RECOMMENDED code-compliant redesign of T2: stiffness ratio 0.22, C3 0.93; 41.9 m within the 42 m EMTC limit; glulam braced frames have no height limit in Winnipeg; level-3 diaphragm transfer 499 kN factored = 8.0 kN/m (CLT spline detail to be designed)')
    if k == 'TA4_D3_G645': st.insert(0, 'earlier timber match for W2 (diagonals from storey 3); rerun with the 3.81 m first storey')
    elif '_G' in k or (N == 12 and bay not in (3200.0, 3600.0)): st.insert(0, 'gravity-target option')
    st.append('Winnipeg only (NBC timber braced-frame height limits); ductile dowel connections')
    desc = TSC.get(lay) or (f'perimeter chevrons + diagonals into C3’s column line from storey {lay[1:]} up (storeys below open beside C3)' if lay[0] == 'D' else lay)
    hs = r.get('storey_h', 3500.0)
    if k.startswith('T2R_') or k.startswith('T2V_'): desc = 'Masoud’s T2 redesigned: glulam beams + CLT, glulam braces instead of CLT shear walls; ' + desc
    rows.append(dict(case=k, by='Ours', grp='Mass timber', site='Winnipeg', scen=(f"{N} storeys: first storey {r.get('first_storey_h', hs) / 1000:g} m, others {hs / 1000:g} m ({r.get('height_m', N * hs / 1000):.2f} m tall); plan {r['bays']} × {r['bays']} bays of " + ('-'.join(f'{x / 1000:g}' for x in r['bay_list']) + ' m (small bays only beside C3, both directions)' if r.get('bay_list') and len(set(r['bay_list'])) > 1 else f"{bay / 1000:g} m") + f" ({sum(r.get('bay_list') or [bay] * r['bays']) / 1000:.1f} m square); {desc}"),
                     N=N, bays=(f"{r['bays']} × {r['bays']} bays of " + ('-'.join(f'{x / 1000:g}' for x in r['bay_list']) + ' m' if r.get('bay_list') and len(set(r['bay_list'])) > 1 else f"{bay / 1000:g} m")), gyp='EMTC', sec='glulam 297×298', K=r['K'], KPS=r.get('Kps', KPS_T), eta=c['ratio'],
                     gov=re.sub(r'^C\d\s+', '', c['gov']) + (' (K_D 0.65)' if 'C1' in c['gov'] else ''), grav=c['grav'], P0=c['P0'], Cu=float(c.get('Cu', CU_T)),
                     Fmax=fi.get('Fmax', c['P0']), tpk=0, end=end, status='; '.join(st), conv=r['converged']))

# timber gravity frame with STEEL braced frames or CONCRETE shear walls (the only lateral systems allowed for mass timber)
TSX = {'P': 'steel HSS chevron braced frames in the middle half of each facade (C3 not engaged)',
       'C': 'perimeter steel HSS chevrons + steel HSS chevrons in the two bays beside C3 (meeting at C3’s line, full height)',
       'D': 'perimeter steel HSS chevrons + one steel HSS diagonal per bay beside C3, from the outer column base up to C3’s top (full height)',
       'R': 'perimeter steel HSS chevrons + full-height reversed steel HSS diagonals beside C3 (from C3’s line at each floor up to the outer column one floor higher)',
       'PO': 'steel HSS chevron braced frames in the 2nd bay from each corner of every facade (long 6 m bays; C3 not engaged)',
       'RO': 'steel HSS chevrons in the 2nd bay from each corner of every facade + full-height reversed steel HSS diagonals in the short bays beside C3 (from C3’s line at each floor up to the outer column one floor higher)',
       'WP': 'reinforced-concrete shear walls, one per bay in the middle half of each facade (C3 not engaged)',
       'WPC': 'perimeter concrete walls + concrete walls on C3’s X gridline in the two END bays (C3 framed by pinned glulam beams)',
       'WPCB': 'perimeter concrete walls + concrete walls on C3’s X gridline in the two END bays + a continuous steel beam at every floor on C3’s line, spanning wall-to-wall over C3 and moment-fixed into both walls'}
for f in sorted(os.listdir('out')):
    m = re.match(r'timber_(T[SC]\d+_.*)\.json$', f)
    if not m: continue
    k = m.group(1); r = json.load(open('out/' + f)); c = r['C3']; fi = r.get('fire') or {}
    lay = r['layout']; N = r['storeys']; bay = r['bay']; tb = r.get('transfer_beam')
    if lay == 'WPC' and tb: lay = 'WPCB'
    end = (f"{fi['fail']['t']:.0f} min" if fi.get('fail') else '> 180 min') if fi else 'fire not run'
    steel = k.startswith('TS'); sc = r['sections']; lay_k = k.split('_')[1].split('-')[0] if k.split('_')[1] in ('PO', 'RO') else lay
    bl = r.get('bay_list'); uneq = bool(bl) and len(set(bl)) > 1
    if uneq: st.insert(0, f'{N}-storey braced set (your 6 / 11 / 12-storey request): short bays only beside C3, 6 m bays elsewhere; inner bay tuned so C3 is at about 100 % in design (stiffness ratio not targeted)')
    elif N == 6 or N == 4: st.insert(0, 'SUPERSEDED by the 6 / 11 / 12-storey braced set with long outer bays (TS6/TS11/TS12 _PO / _RO)')
    st = []
    if not r['converged']: st.append('design not converged')
    if r['beta'] < 0.05: st.append('C3 not engaged by the lateral system — stiffness ratio ≈ 0 (no restraint)')
    if k == 'TS4_R_6200': st.insert(0, 'earlier timber + steel-bracing option (equal 6.2 m bays); rerun with the 3.81 m first storey')
    if k == 'TC4_WPCB-W610x140_7000': st.insert(0, 'earlier timber + concrete-wall option (W610×140 over C3 fixed into the walls); rerun with the 3.81 m first storey')
    if k.startswith('TC4_WPCB') and k != 'TC4_WPCB-W610x140_7000': st.insert(0, 'beam-size tuning run (stiffer beam → higher stiffness ratio, lower start-of-fire load)')
    if k == 'TC4_WPC_6200': st.insert(0, 'shows why the beam is needed: glulam beams are pinned, so walls next to C3 do not restrain it')
    if steel:
        st.append('steel: braces ' + ', '.join(f'{a}={v}' for a, v in sc['br'].items()) + '; braced-bay columns (steel W) ' + ', '.join(f'tier{t}={v}' for t, v in sc['scol'].items()) + '; CSA S16-24 13.3 (n = 1.34), conventional construction Type CC, RdRo = 1.95 (Winnipeg)')
    else:
        w = r.get('walls') or {}
        st.append(f"concrete walls {w.get('t_mm')} mm, f'c 35 MPa, ρv = ρh = 0.0025, CSA A23.3-24 shear/flexure checked per storey, conventional construction RdRo = 1.95" + (f'; steel beam {tb} on C3’s line (S16 13.5/13.4 checked, beam group max {r.get("beam_groups", {}).get("tb", 0):.2f})' if tb else ''))
    hs = r.get('storey_h', 3500.0)
    rows.append(dict(case=k, by='Ours', grp='Mass timber', site='Winnipeg',
                     scen=f"{N} storeys: first storey {r.get('first_storey_h', hs) / 1000:g} m, others {hs / 1000:g} m ({r.get('height_m', N * hs / 1000):.2f} m tall); plan {r['bays']} × {r['bays']} bays of " + ('-'.join(f'{x / 1000:g}' for x in bl) + f' m ({sum(bl) / 1000:.1f} m square; short bays only beside C3, both directions)' if uneq else f'{bay / 1000:g} m') + '; glulam columns/beams + CLT floors; LATERAL: ' + TSX.get(lay_k, lay),
                     N=N, bays=f"{r['bays']} × {r['bays']} bays of " + ('-'.join(f'{x / 1000:g}' for x in bl) + ' m' if uneq else f'{bay / 1000:g} m'), gyp='EMTC', sec='glulam 297×298', K=r['K'], KPS=r.get('Kps', KPS_T), eta=c['ratio'],
                     gov=re.sub(r'^C\d\s+', '', c['gov']) + (' (K_D 0.65)' if 'C1' in c['gov'] else ''), grav=c['grav'], P0=c['P0'], Cu=float(c.get('Cu', CU_T)),
                     Fmax=fi.get('Fmax', c['P0']), tpk=0, end=end, status='; '.join(st), conv=r['converged']))

# Masoud's latest cases
BC, FI = hd['braced_c3.json'], hd['fire.json']


def mgov(key):
    a = hd[f'ambient_{key}.json']['c3']
    u, n = max((v['u'], n) for n, v in a.items() if not n.startswith('Fire'))
    g = a.get('C2 1.25D+1.5L+1.0S', {}).get('u')
    return u, re.sub(r'\s*\(.*\)$', '', re.sub(r'^C\d+\s+', '', n)), g


def lin(runs, K=None):
    for r in runs:
        if r.get('spring', 'linear') == 'linear' and r.get('heat', 'en') == 'en' and r['load'] == 'D+0.25L+0.25S' and \
                (K is None or abs(float(r['K']) - K) < 0.05):
            return r


def mend(r):
    f = r.get('fail')
    if f and f != 'None':
        f = eval(f) if isinstance(f, str) else f; return f"{f['t']:.0f} min"
    return '> 180 min'


MAS = [('S2', 'fire', 'S2', 70.525, 'Steel moment frame', 'Winnipeg', 6, 1, 's'), ('S2E', 'bc', 'S2E', None, 'Steel moment frame', 'Vancouver', 6, 1, 's'),
       ('S0', 'fire', 'S01', 0.0, 'Steel braced — low restraint', 'Winnipeg', 12, 2, 's'), ('S1', 'fire', 'S01', 15.104, 'Steel braced — low restraint', 'Winnipeg', 12, 2, 's'),
       ('W1', 'bc', 'W1', None, 'Steel braced — low restraint', 'Winnipeg', 12, 2, 's'),
       ('S1W', 'bc', 'S1W', None, 'Steel braced — high restraint', 'Winnipeg', 12, 2, 's'), ('S1V', 'bc', 'S1V', None, 'Steel braced — high restraint', 'Winnipeg', 12, 2, 's'),
       ('W2', 'bc', 'W2', None, 'Steel braced — high restraint', 'Winnipeg', 12, 2, 's'), ('S1E', 'bc', 'S1E', None, 'Steel braced — high restraint', 'Vancouver', 12, 2, 's'),
       ('E1', 'bc', 'E1', None, 'Steel braced — high restraint', 'Vancouver', 12, 2, 's'), ('E2', 'bc', 'E2', None, 'Steel braced — high restraint', 'Vancouver', 12, 2, 's'),
       ('T0', 'fire', 'T01', 0.0, 'Mass timber', 'Winnipeg', 4, 1, 't'), ('T1', 'fire', 'T01', 7.83, 'Mass timber', 'Winnipeg', 4, 1, 't'),
       ('T2', 'fire', 'T2', 34.943, 'Mass timber', 'Winnipeg', 11, 1, 't')]
MBAYS = {'T2': '3 × 4 m grid'}
for case, src, key, K, grp, site, N, gyp, mat in MAS:
    u, g, gr = mgov(key)
    if src == 'bc':
        v = BC[key]; r = lin(v['runs']); K = v['K']; P0 = v['P0']
    else:
        v = FI[case]; r = lin(v['runs'], K); P0 = float(v['P0'])
    m = max(r['hist'], key=lambda x: x['F'])
    t = TXT.get(case, {})
    rows.append(dict(case=case, by='Masoud', grp=grp, site=site, scen=t.get('scen', ''), N=N, bays=MBAYS.get(case, '4 × 6 m'), gyp=gyp,
                     sec='W310×97' if mat == 's' else 'glulam 297×298', K=K, KPS=KPS_S if mat == 's' else KPS_TM, eta=u, gov=g, grav=gr,
                     P0=P0, Cu=CU_S if mat == 's' else CU_TM, Fmax=m['F'], tpk=(m['t'] if m['F'] > P0 * 1.001 else 0), end=mend(r),
                     status=t.get('status', '')))


# ---------- design-criteria grade ----------
# A fully meets NBC 2020 + CSA S16-24 / O86:24 as designed
# B minor: C3 over by <= 5 %, or compliant only through a stated project assumption, or at the limit with the W310x97 swap
# C moderate: C3 over by 5-15 %, or a code provision only partly applied, or the design did not converge
# D major: C3 over by > 15 %, a code limit exceeded (height / system), or the design is not usable
C97 = json.load(open('out/check97.json')) if os.path.exists('out/check97.json') else {}
CL3 = 'C3 (W310×97) is Class 3 but is part of the seismic SFRS; S16-24 requires Class 1/2 for these columns'
SPECIAL = {
    'M_S1E': ('C', CL3 + ' (27.5.5.3, LD CBF braced-bay column). Strength is fine (0.52)'),
    'M_S1VE': ('C', CL3 + ' (27.5.5.3, LD CBF braced-bay column). Strength is fine (0.48)'),
    'M_E1': ('C', CL3 + ' (27.5.5.3, LD CBF braced-bay column). Strength is fine (0.48)'),
    'M_E2': ('C', CL3 + ' (Type D EBF column, 27.7). Strength 0.975'),
    'MFV_107': ('C', 'designed with W310×107 (Class 2); the W310×97 specimen is Class 3 in the Type MD MRF (27.2.3.1 needs Class 1/2) and at 1.001 in strength'),
    'MFC_G13': ('D', 'design did not converge; C3 in the MRF is wind-governed and sheds gravity — not usable'),
    'S2E': ('D', 'his: C3 is in the Type LD MRF but is Class 3 (27.4 needs Class 1, or Class 2 with the strong-column check); his own output shows strong-column/weak-beam ratio 0.25 (min, needs ≥ 1.0; 0.43 at C3’s joint) and C3 panel-zone demand 7.8× the capacity (doublers needed, not designed)'),
    'W2': ('D', 'our full recheck of the same building (M_W2) gives 1.24: the wind force in the diagonals lands on C3’s top (1.25D+1.4W+0.5L); his 1.02 is the gravity check only'),
    'S1E': ('C', 'his: ' + CL3 + ' (27.5.5.3); Clause 27 capacity design applied to C3 only, not to the other braced-bay columns'),
    'E1': ('C', 'his: ' + CL3 + ' (27.5.5.3, LD CBF braced-bay column)'),
    'E2': ('C', 'his: ' + CL3 + ' (Type D EBF column, 27.7)'),
    'T2': ('D', 'his: CLT platform shear walls are limited to 30 m (NBC 2020 Table 4.1.8.9); T2 is 41.9 m'),
}


def grade(r):
    k = r['case']
    if k in SPECIAL: return SPECIAL[k]
    eta = r['eta']; base = k.split('_BF')[0]
    if k.endswith('_107'):
        e97 = C97.get(k, {}).get('ratio', eta)
        if e97 <= 1.0: return 'A', f'designed with W310×107; the W310×97 specimen also passes ({e97:.2f})'
        if e97 <= 1.05: return 'B', f'designed with W310×107; the W310×97 specimen is at {e97:.3f} — at the limit'
        return 'C', f'W310×97 specimen over capacity ({e97:.2f})'
    conv = r.get('conv', True)
    who = 'his: ' if r['by'] == 'Masoud' else ''
    if eta > 1.15: return 'D', f'{who}C3 over capacity by {100 * (eta - 1):.0f} %'
    if eta > 1.05: return 'C', f'{who}C3 over capacity by {100 * (eta - 1):.0f} %' + ('' if conv else '; design not converged')
    if not conv: return 'C', 'design did not converge'
    if eta > 1.0: return 'B', f'{who}C3 over capacity by {100 * (eta - 1):.1f} %'
    if '_BF' in k: return 'A', 'same design as M_S1V (fire scenario only)'
    note = 'meets all checks' if r['by'] == 'Ours' else 'his own checks pass'
    if r['by'] == 'Masoud' and k == 'S2': note = 'his η is gravity-level; our full recheck of the same building (M_S2) gives 0.995 — passes'
    if r['by'] == 'Masoud' and k in ('S0',): note = 'standard test of the S0/S1 load'
    return 'A', note


for r in rows:
    r['grade'], r['why'] = grade(r)

BREAK = 'BRACING HAS A VERTICAL BREAK (C3-line braces start above storey 1) — excluded by your full-height-brace rule; NBC/S16/O86 permit it in Winnipeg (low seismic) provided the floor transfer at the break is designed'
for r in rows:
    k = r['case']; brk = False
    if k in model.BUILD and model.BUILD[k].get('c3kmin', 1) > 1: brk = True
    if re.match(r'^T(A4|AV|2R|2V)_(D\d+|C2)(_|$)', k) or re.match(r'^TA4_(D\d+|C2)', k): brk = True
    if brk and BREAK not in r['status']: r['status'] = BREAK + '; ' + r['status'].replace('RECOMMENDED', 'previously recommended')

GLB = 'LATERAL SYSTEM IS GLULAM BRACING — excluded by your rule that mass timber is braced only by steel bracing or concrete shear walls (kept for reference; code-compliant)'
for r in rows:
    if r['grp'] == 'Mass timber' and r['by'] == 'Ours' and not re.match(r'^T[SC]\d+_', r['case']) and GLB not in r['status']:
        r['status'] = GLB + '; ' + r['status'].replace('RECOMMENDED', 'previously recommended')

ORDER = ['Steel moment frame', 'Steel braced — low restraint', 'Steel braced — high restraint', 'Mass timber']
rows.sort(key=lambda r: (ORDER.index(r['grp']), r['by'] != 'Masoud', r['case']))

# ---------- symmetry (lateral system mirrored about both plan axes through C3; checked by symcheck.py and on Masoud's models) ----------
ASYM = {'T0': 'Masoud’s T0/T1 building: the four CLT shear walls are in a pinwheel layout (one bay per facade, each shifted the same way round), not mirror-symmetric about C3',
        'T1': 'Masoud’s T0/T1 building: the four CLT shear walls are in a pinwheel layout (one bay per facade, each shifted the same way round), not mirror-symmetric about C3'}
asym_rows = [r for r in rows if r['case'] in ASYM]
rows = [r for r in rows if r['case'] not in ASYM]
for r in asym_rows:
    if not r['status'].startswith(ASYM[r['case']]): r['status'] = ASYM[r['case']] + '; ' + r['status']

# ---------- workbook ----------
wb = Workbook(); ws = wb.active; ws.title = 'Symmetric designs'
F = 'Arial'; thin = Side(style='thin', color='BFBFBF')
# (header, key or formula spec, number format, width, wrap)
COLS = [('Case', 'case', None, 30, False), ('By', 'by', None, 8, False), ('Design-criteria grade (A–D)', 'grade', None, 10, False),
        ('Stiffness ratio K_NS/K_PS', '=K_NS/K_PS', '0.000', 11, False), ('C3 utilization in design (worst)', 'eta', '0.00', 11, False),
        ('Gravity-only utilization (1.25D+1.5L+1.0S)', 'grav', '0.00', 12, False), ('Utilization at start of fire P0/Cu', '=P0/Cu', '0.00', 11, False),
        ('Max utilization during fire Fmax/Cu', '=Fmax/Cu', '0.00', 11, False), ('Time of Fmax (min)', 'tpk', '0', 9, False), ('End of run', 'end', None, 11, False),
        ('K_NS (kN/mm)', 'K', '0.00', 10, False), ('K_PS = EA/L (kN/mm)', 'KPS', '0.0', 10, False), ('Governing load combination', 'gov', None, 24, True),
        ('P0 = D+0.25L+0.25S (kN)', 'P0', '#,##0', 11, False), ('Cu, no φ (kN)', 'Cu', '#,##0', 9, False), ('Fmax in hybrid fire run (kN)', 'Fmax', '#,##0', 11, False),
        ('Frame type', 'grp', None, 24, False), ('Site', 'site', None, 10, False), ('Scenario', 'scen', None, 46, True), ('Storeys', 'N', None, 8, False),
        ('Bays', 'bays', None, 14, False), ('Gypsum layers on C3', 'gyp', None, 9, False), ('C3 section', 'sec', None, 16, False),
        ('Status / notes', 'status', None, 50, True), ('Why this grade', 'why', None, 50, True)]
def write_sheet(ws, rows):
    hdr = [c[0] for c in COLS]
    COL = {c[1]: get_column_letter(i) for i, c in enumerate(COLS, 1) if not c[1].startswith('=')}
    NAMEKEY = {'K_NS': 'K', 'K_PS': 'KPS', 'P0': 'P0', 'Cu': 'Cu', 'Fmax': 'Fmax'}
    ws.append(hdr)
    for c in ws[1]:
        c.font = Font(name=F, bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='404040')
        c.alignment = Alignment(wrap_text=True, vertical='center', horizontal='center'); c.border = Border(top=thin, bottom=thin, left=thin, right=thin)
    blue = PatternFill('solid', fgColor='DCE9FB'); grpfill = PatternFill('solid', fgColor='EDEDED')
    GF = {'A': 'C6EFCE', 'B': 'FFF2CC', 'C': 'F8CBAD', 'D': 'FF8B8B'}
    cur = None; rr = 2
    for r in rows:
        if r['grp'] != cur:
            cur = r['grp']; ws.cell(rr, 1, cur).font = Font(name=F, bold=True)
            for cc in range(1, len(hdr) + 1): ws.cell(rr, cc).fill = grpfill
            rr += 1
        red = r['grade'] in ('C', 'D')
        for cc, (h_, key, fmt, w_, wrap) in enumerate(COLS, 1):
            if key.startswith('='):
                a, b_ = key[1:].split('/'); v = f'={COL[NAMEKEY[a]]}{rr}/{COL[NAMEKEY[b_]]}{rr}'
            elif key == 'case':
                v = label(r['case']) if r['by'] == 'Ours' else r['case']
            else:
                v = r[key]
                if isinstance(v, float): v = round(v, 3 if key in ('eta', 'grav') else 2 if key == 'K' else 1)
            c = ws.cell(rr, cc, v)
            c.font = Font(name=F, size=10, color=('C00000' if red else '0B3D91' if r['by'] == 'Masoud' else '000000'))
            c.alignment = Alignment(wrap_text=wrap, vertical='top', horizontal=('center' if key == 'grade' else None))
            c.border = Border(top=thin, bottom=thin, left=thin, right=thin)
            if r['by'] == 'Masoud': c.fill = blue
            if fmt: c.number_format = fmt
            if key == 'grade': c.fill = PatternFill('solid', fgColor=GF[r['grade']]); c.font = Font(name=F, size=11, bold=True)
            if key == 'eta' and r['eta'] > 1.0 + 1e-9: c.font = Font(name=F, size=10, bold=True, color='C00000')
        rr += 1
    for i, c in enumerate(COLS, 1): ws.column_dimensions[get_column_letter(i)].width = c[3]
    ws.row_dimensions[1].height = 58; ws.freeze_panes = 'D2'; ws.auto_filter.ref = f'A1:{get_column_letter(len(hdr))}{rr - 1}'


write_sheet(ws, rows)
write_sheet(wb.create_sheet('Asymmetric (moved)'), asym_rows)


n = wb.create_sheet('Notes')
notes = [('Notes', ''),
         ('Storey heights', 'Every one of our models has a 3.81 m first storey (C3 is 3.81 m). Steel models: all storeys 3.81 m. Timber: storeys above are 3.5 m (4- and 6-storey), 3.81 m (11-storey, 41.9 m) and 3.47 m (12-storey, 41.98 m ≤ 42 m EMTC limit). Masoud’s rows are his own models.'),
         ('Blue rows', 'Masoud’s cases, from his current main branch data (data/hfp-data.js); not rechecked by us except where the status says so.'),
         ('Stiffness ratio', 'K_NS / K_PS: substructure axial stiffness at C3 (building with C3 removed, unit load at C3’s top) over the specimen’s EA/L.'),
         ('K_PS', 'W310×97: 654.4 kN/mm (L 3759 mm). Glulam 297×298: 239.3 kN/mm in all our timber designs (C3 = first storey, 3.81 m), 242.5 kN/mm in Masoud’s model.'),
         ('C3 utilization in design', 'Worst ratio over all NBC 2020 combinations: CSA S16-24 (steel) or CSA O86:24 (timber), incl. dynamic wind, notional loads, U2 and, in Vancouver, Clause 27 capacity design.'),
         ('Gravity-only utilization', 'C3 ratio under 1.25D + 1.5L + 1.0S alone (live-load reduction applied).'),
         ('Cu', 'Unfactored buckling resistance (no φ): W310×97 3484 kN (KL 3.81 m, weak axis); our glulam 1600 kN (KL 3.5 m, K_D 1.0) or 1542 kN in the T2 redesigns (KL 3.81 m); Masoud’s glulam 1542 kN (KL 3.81 m).'),
         ('P0', 'C3 force at the start of the fire test, D + 0.25L + 0.25S.'),
         ('Fmax', 'Largest C3 force in the hybrid fire run (EN 1993-1-2 heating, linear K_NS spring; Masoud’s timber_hybrid for glulam). Glulam does not expand, so Fmax = P0.'),
         ('Gypsum', '15.9 mm Type X layers on C3: 2 on the 10+ storey steel buildings, 1 on the 6-storey ones. EMTC = encapsulated mass timber construction.'),
         ('Gravity-target options', 'Designs sized so C3 sits near 100 % with a gravity combination governing: M_S01_11, M_S1W_G65, M_S1V_G72, MFP_G11 (wind still governs, see status), TA4_P_G62, TA4_C_G73, TB8_3350_P, TB8_4000_C.'),
         ('Design-criteria grade', 'A = fully meets NBC 2020 + CSA S16-24 / O86:24 as designed. B = minor: C3 over by up to 5 %. C = moderate: C3 over by 5–15 %, a code requirement not met although strength is fine (e.g. Class 3 C3 in a seismic SFRS), a provision only partly applied, or the design did not converge. D = major: C3 over by more than 15 %, a code limit exceeded (height or system), or not usable. Masoud’s rows are graded from his own checks unless we rechecked them.'),
         ('Timber checks', 'Our timber designs are checked for NBC 2020 wind cases A–D (incl. 0.15 B eccentricity), wind as companion load (1.25D+1.5L+0.4W), seismic ESFP for Winnipeg (Rd = Ro = 1.5, wind governs), h/500 drift, O86:24 members and ductile brace connections. Not yet designed for any timber option: CLT diaphragm panel connections, chords/collectors, hold-downs and foundations.'),
         ('Symmetry', 'Every design on the first sheet has its lateral system mirror-symmetric about both plan axes through C3 (checked for every steel model with symcheck.py, for Masoud’s models from his element data, and by construction for our timber layouts). Masoud’s T0/T1 has pinwheel CLT walls and is on the Asymmetric sheet.'),
         ('Formulas', 'Stiffness ratio, utilization at start of fire and max utilization during fire are live formulas on the K_NS, K_PS, P0, Cu and Fmax columns.'),
         ('Red text', 'Options graded C or D (not up to the design criteria in a significant way) are in red.')]
for i, (a, b_) in enumerate(notes, 1):
    n.cell(i, 1, a).font = Font(name=F, bold=True); c = n.cell(i, 2, b_); c.font = Font(name=F); c.alignment = Alignment(wrap_text=True, vertical='top')
n.column_dimensions['A'].width = 26; n.column_dimensions['B'].width = 120
wb.save(OUTF); print(len(rows), 'rows ->', OUTF)
