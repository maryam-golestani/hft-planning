"""Design assumptions for all cases -> out/assumptions.json (read by the tool's Design assumptions tab and export.py).
Collects the inputs from model.py (geometry, sections, loads), out/braced_design.json (designed braces, girders, columns),
out/lateral.json (wind and seismic) and out/ambient_*.json (C3 live load reduction, K_D, K_NS).
    python assumptions.py
"""
import json, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import model

L = json.load(open('out/lateral.json'))
BD = json.load(open('out/braced_design.json')) if os.path.exists('out/braced_design.json') else {}
AK = {'S0': 'S01', 'W1': 'W1', 'W2': 'W2', 'S1E': 'S1E', 'E2': 'E2', 'S2': 'S2', 'S2E': 'S2E', 'T0': 'T01', 'T1': 'T01', 'T2': 'T2'}
PHYS = ['S0', 'W1', 'S2', 'T0', 'T1', 'T2']
ORDER = ['S0', 'W1', 'W2', 'S1E', 'E2', 'S2', 'S2E', 'T0', 'T1', 'T2']
H = model.H / 1000
nm = lambda s: s.replace('x', '×') if s else s


def amb(k):
    p = f'out/ambient_{k}.json'
    return json.load(open(p)) if os.path.exists(p) else None


def braces(k):
    b = BD.get(k, {}).get('brsec') or {}
    if k == 'S01':
        return 'perimeter chevrons, 4 X bays + 4 Y bays: HSS203×203×9.5 storeys 1–6, HSS178×178×8.0 storeys 7–12'
    g = lambda ln: ' / '.join(nm(b.get(f'{ln}{i}', '—')) for i in range(3))
    s = f'perimeter chevrons, X bays {g("px")}, Y bays {g("py")} (storeys 1–4 / 5–8 / 9–12)'
    lay = {'X_end': 'tension-only X braces in the two end bays of gridline C', 'diag_ten': 'tension-only diagonals from C3 top to the adjacent column bottoms',
           'chevron': 'chevron braces in the two bays beside C3', 'ebf': 'EBF braces to 1 m shear links beside C3'}
    c3b = model.BUILD[k].get('c3b')
    if c3b:
        s += f'; gridline C: {lay[c3b]}, {g("c")}'
    if BD.get(k, {}).get('girder'):
        s += f'; chevron beams {nm(BD[k]["girder"])} (capacity design)'
    if BD.get(k, {}).get('links'):
        s += f'; link beams {nm(BD[k]["links"]["0"])}'
    return s


def cols(k, b):
    up = BD.get(k, {}).get('cols') or {}
    if b['mat'] == 'timber':
        return 'glulam 297×298 (Spruce-Pine 20f-EX) all storeys' + ('; wall-line columns replaced by the CLT walls' if k == 'T2' else '')
    if b['sys'] == 'mf':
        base = 'C3 storey 1 W310×97; others storeys 1–2 W310×118, 3–6 W310×97'
    else:
        base = 'C3 storey 1 W310×97; storeys 1–8 W310×97 (brace columns storeys 1–4 W310×118), 9–12 W310×67'
    if up:
        base += f'; {len(up)} column groups upsized in the lateral design (up to {nm(max(up.values(), key=lambda s: int(s.split("x")[1])))})'
    return base


def floor(b, k):
    if b['sys'] in ('braced', 'mf'):
        g = 'W410×46 girders with shear tabs' if b['sys'] == 'braced' else ('moment-frame girders ' + (nm(BD[k]['mf']['0']) if BD.get(k, {}).get('mf') else 'W410×60 (stand-in for your model)'))
        if BD.get(k, {}).get('mfy'):
            g = ('moment-frame girders X ' + ' / '.join(nm(BD[k]['mf'][str(i)]) for i in range(3)) + ', Y gridline beams '
                 + ' / '.join(nm(BD[k]['mfy'][str(i)]) for i in range(3)) + ' (storeys 1–2 / 3–4 / 5–6)')
        return f'composite deck 76 mm + 65 mm NWC (140 mm), W310×33 infill beams at 3 m, {g}; composite I (S16 17.3.2, I_e)'
    if b['sys'] == 'glulam':
        return '5-ply CLT 175 mm spanning 6 m + 60 mm concrete topping, glulam girders 265×570 with knife-plate hangers'
    return '7-ply CLT 245 mm point-supported, 4 m major / 3 m minor span, 38 mm gypcrete, no beams'


def lateral(k, b):
    S = L.get(k, {})
    if k == 'T01':
        return 'CLT shear walls in 4 perimeter bays (equivalent diagonals), wind only'
    if k == 'T2':
        return 'CLT shear walls 7-ply 245 mm, 2 × 18 m + 2 × 16 m on the perimeter'
    if b['sys'] == 'mf':
        if k == 'S2E':
            return ('moment connections on all 10 gridlines; SFRS = CSA S16-24 Type LD MRF (R_d 2.0, R_o 1.3) on the 8 gridlines not through C3 '
                    '(C3, W310×97, is Class 3, so its two gridlines are not part of the SFRS and are checked for drift compatibility, S16 27.1.4)')
        return 'moment frames on all 10 gridlines, wind design'
    c = {'X_end': ' + tension-only X braces on gridline C (wind)', 'diag_ten': ' + tension-only diagonals into C3 (wind)',
         'chevron': ' + Type LD CBF chevrons beside C3 (seismic)', 'ebf': ' + ductile EBF beside C3 (seismic)'}.get(b.get('c3b'), '')
    return 'perimeter chevron braced frames (concentric), wind design' + c


DL = {  # itemized floor dead loads, kPa (Canadian build-up)
    'steel braced': [('Composite slab, 76 deck + 65 NWC', 2.60), ('Steel framing', 0.30), ('Fire protection allowance', 0.05)],
    'steel MF': [('Composite slab, 76 deck + 65 NWC', 2.60), ('Steel framing incl. frame beams', 0.40), ('Fire protection allowance', 0.05)],
    'glulam + CLT': [('5-ply CLT 175 mm', 0.86), ('60 mm concrete topping', 1.41), ('Glulam girders', 0.13), ('Encapsulation, 2 × 15.9 mm Type X', 0.26)],
    'point-supported CLT': [('7-ply CLT 245 mm', 1.20), ('Acoustic mat + 38 mm gypcrete', 0.80), ('Encapsulation, 2 × 15.9 mm Type X', 0.26)]}
for v in DL.values():
    v += [('Ceiling, sprinklers, MEP', 0.50), ('Flooring', 0.10), ('Partitions (NBC 4.1.4.1, as dead)', 1.00)]
DLK = {'S01': 'steel braced', 'S2': 'steel MF', 'T01': 'glulam + CLT', 'T2': 'point-supported CLT'}

HEAD = ['Case', 'Test', 'Location and code', 'Storeys, height, grid', 'Floor system', 'Lateral system', 'Columns',
        'Braces / walls', 'Dead floor / roof (kPa)', 'Live, LLR at C3', 'Snow (kPa)', 'Wind V x / y (kN)', 'Earthquake', 'C3 governing combination, η', 'K_NS (kN/mm)', 'C3 fire protection']
ROWS = []
for t in ORDER:
    k = AK[t]; b = model.BUILD[k]; ld = model.LOADS[k]; S = L.get(k, {}); A = amb(k)
    site = b.get('site', 'Winnipeg')
    sp = next(e for e in A['elems'] if e['k'] == 'spec') if A else {}
    w = S.get('wind') or {}
    wtx = f"{w['x']['V']:.0f} / {w['y']['V']:.0f}, {w['x']['proc']}" if w else '—'
    sz = S.get('seismic')
    etx = (f"ELF, site class C, R_d R_o {sz['x']['RdRo']}, V {sz['x']['V']:.0f} / {sz['y']['V']:.0f} kN" if sz else 'not required (Winnipeg, S_a(0.2) = 0.08 g)')
    c3 = A['c3'] if A else {}
    g = max((n for n in c3 if not n.startswith('Fire')), key=lambda n: c3[n]['u']) if c3 else None
    gtx = f"{g.split(' ', 1)[1]}: {c3[g]['P']:.0f} kN, η {c3[g]['u']:.2f}" if g else '—'
    fl = sum(x for _, x in DL[DLK[k if k in DLK else ('S01' if b['sys'] == 'braced' else 'S2')]])
    ROWS.append([t, 'physical' if t in PHYS else 'numerical', f"{site}; NBC 2020, CSA {'S16-24' if b['mat'] == 'steel' else 'O86-19'}",
                 f"{b['N']} st, {b['N'] * H:.1f} m, {b['nx']} × {b['ny']} bays of {b['sx'] / 1000:g} × {b['sy'] / 1000:g} m",
                 floor(b, k), lateral(k, b), cols(k, b), braces(k) if b['sys'] == 'braced' else ('—' if b['sys'] == 'mf' else ('CLT walls as equivalent steel diagonals, A = 20 000 mm² per bay' if k == 'T01' else 'CLT walls as equivalent diagonals (A 6000 / 4500 / 3000 mm² by storey third) + vertical CLT strips (105 × 3000 mm) on the wall lines')),
                 f"{ld['D']:.2f} / {ld['Droof']:.2f}", f"{ld['L']} kPa office, LLR {sp.get('llr', 1):.3f}", f"{ld['S']} (roof)",
                 wtx, etx, gtx, f"{A['Kc3']:.1f}" if A and t not in ('S0', 'T0') else '0 (standard test)',
                 ('2 × 15.9 mm Type X (31.8 mm), board box' if (b['mat'] == 'steel' and b['N'] == 12) else '1 × 15.9 mm Type X' + (', board box' if b['mat'] == 'steel' else ', directly fixed'))])

SECTIONS = [
    ('Location and code basis', [
        ('Sites', 'Winnipeg (all physical cases and W2) and Vancouver (S1E, E2, S2E). NBC 2020, CSA S16-24 (steel), CSA O86-19 (glulam, CLT), CAN/ULC-S101 (fire test).'),
        ('Importance', 'Normal importance: I_w = 1.0 (ULS), 0.75 (SLS); I_s = 1.0; I_E = 1.0.')]),
    ('Materials', [
        ('Steel', 'W shapes CSA G40.21 350W (F_y = 350 MPa, E = 200 GPa); HSS braces 350W class C (R_y F_y = 460 MPa for capacity design).'),
        ('Glulam', 'Spruce-Pine 20f-EX (specimen: CSP SplitLam ANSI 20F-EX SP, 297 × 298 mm): f_c = 25.2 MPa, f_b = 25.6 MPa, E = 10.3 GPa (E_05 = 0.87E in buckling), φ = 0.8 compression, 0.9 bending.'),
        ('CLT', 'E_0 = 11.7 GPa (longitudinal layers), shear modulus 500 MPa in the floor strips; 5-ply 175 mm (T0/T1), 7-ply 245 mm (T2).'),
        ('Concrete', "Deck slab and topping NWC f'_c = 25 MPa, E_c = 22.5 GPa, n = 8.9.")]),
    ('Dead loads (floor, kPa)', [(f'{k}', ', '.join(f'{a} {x:.2f}' for a, x in v) + f'; total {sum(x for _, x in v):.2f} kPa') for k, v in DL.items()]
     + [('Roof dead', 'Steel 4.05 (braced) / 4.15 (moment frame), glulam + CLT 2.35, point-supported CLT 2.56 kPa. Column self-weight 1.0–1.1 kN/m (steel), 0.73 kN/m (glulam).')]),
    ('Live, roof and snow loads', [
        ('Office live load', 'L = 2.4 kPa on every suspended floor (NBC Table 4.1.5.3, offices above the first storey). No 4.8 kPa corridor or first-storey zones (no floor plan); the ground floor is slab-on-grade and does not load C3.'),
        ('Partitions', '1.0 kPa, counted as dead (NBC 4.1.4.1).'),
        ('Live load reduction', 'NBC 4.1.5.9: columns 0.3 + √(9.8/B), B = tributary area summed over the floors above (> 20 m²); girders 0.82. C3: 0.457 (12-st steel), 0.533 (S2, S2E), 0.601 (T0/T1), 0.586 (T2). Used in the ambient and the fire combinations.'),
        ('Roof live load', 'Not applied: the 1.0 kPa roof live load is not combined with snow, which is larger.'),
        ('Snow (all cases, Winnipeg)', 'S = I_s[S_s(C_b C_w C_s C_a) + S_r] = 1.0 × [1.9 × 0.8 × 1 × 1 × 1 + 0.2] = 1.72 kPa on the roof (S_s 1.9, S_r 0.2 kPa, NBC Table C-2; check against the 2020 table). Mid-range nationally, lower than Ottawa (S_s about 2.4) or Quebec City (about 3.6). Kept for the Vancouver cases too.')]),
    ('Wind (NBC 2020 4.1.7)', [
        ('Pressure', 'q_1/50 = 0.45 kPa (Winnipeg and Vancouver), open terrain, C_p +0.8 / −0.5. Static procedure (C_g = 2.0) where f_n > 1 Hz; dynamic procedure (C_e = (z/10)^0.28, gust factor from B, s, F, 1.5% damping) where f_n < 1 Hz.'),
        ('Cases', 'Case A full ±X, ±Y in the member checks; B (75% with 15% eccentricity) and C (75% X and Y together) in the brace and column design. Notional loads 0.005 × factored gravity, P-Δ by U_2 (S16 8.4). SLS drift limit h/500.')]),
    ('Earthquake (NBC 2020 4.1.8)', [
        ('Winnipeg', 'Not required: S_a(0.2) = 0.08 g.'),
        ('Vancouver (S1E, E2, S2E)', 'Equivalent static force procedure, site class C, 6th-generation hazard (Adams et al. 2019, 12CCEE Table 2; NRCan tool not reachable). M_v = 1.0, J = 1.0, I_E = 1.0, F_t = 0.07 T V, accidental torsion ±0.10 D_n, combination 1.0D + 0.5L + 0.25S ± E.'),
        ('Systems', 'S1E Type LD CBF chevrons (R_d 2.0, R_o 1.3); E2 ductile EBF beside C3 (4.0 × 1.5) with Type LD perimeter chevrons, so R_d R_o = 2.6 governs in X; S2E Type LD MRF (2.0 × 1.3) without the two gridlines through C3 (C3 Class 3, S16 27.4.2.1), strong column / weak beam at every SFRS joint in X and Y, Class 1 beams, Class 1 or 2 columns. Capacity design of beams and columns; drift ≤ 2.5% h_s.')]),
    ('Load combinations', [
        ('Ambient (NBC Table 4.1.3.2.-A)', '1.4D; 1.25D + 1.5L + 1.0S; 1.25D + 1.5S + 1.0L; 1.25D + 1.4W + 0.5L; 0.9D + 1.4W; seismic 1.0D + 0.5L + 0.25S ± 1.0E. CSA O86 K_D = 0.65 for 1.4D, K_D = 1 − 0.5 log(P_D/P_S) ≥ 0.65 for gravity, 1.15 for wind.'),
        ('Fire', 'Reference D + 0.25L + 0.25S (point-in-time live load, user decision 2026-12-02); also D + 0.5L + 0.25S (NBC Commentary) and D + L + 0.25S. Standard test check: CAN/ULC-S101 App. C test load P_r/α, α = (1.25r + 1.5)/(r + 1), r = D/L.')]),
    ('Fire protection and fire analysis', [
        ('Protection', 'Type X gypsum 15.9 mm (5/8"): two layers (31.8 mm) on C3 in the 12-storey steel buildings S0, W1, W2, S1E, E2 (M, 2026-12-04; NBC D-2.6.1.F gives 2 h for M/D = 79 >= 75); one layer in S2, S2E and the glulam cases, as purchased. NBC 2020 encapsulated mass timber above 6 storeys (T2) would need 2 h columns, normally two layers.'),
        ('Fire exposure', 'ISO 834 / CAN/ULC-S101 standard fire, heating only (no cooling, the actuator cannot apply tension).'),
        ('Section thermal analysis', '2D heat transfer (heat.py, default) or EN simplified: steel EN 1993-1-2 protected-steel with λ = 0.2 W/mK and a 12 min moisture plateau per layer (d_p = 15.9 or 31.8 mm); glulam EN 1995-1-2 reduced section (t_ch = 30.5 min, t_f = 40 min, β_n = 0.7 mm/min, d_0 = 7 mm).'),
        ('Column model', '2D corotational fibre column 3759 mm, fixed-fixed, L/1000 bow; steel dispBeamColumnThermal + Steel01Thermal (EN 1993-1-2 reductions); building condensed to an axial spring K_NS (linear, or nonlinear pushover backbone for the braced and S2E cases).'),
        ('Failure', 'Force back to P_0 after the peak (main), F < 50% P_0, EN 1363-1 contraction h/100 and rate 3h/1000 per min, loss of stability (k_t ≤ 0 or non-convergence), buckling F ≥ N_b,fi.')]),
    ('Analysis assumptions', [
        ('Model', 'OpenSeesPy 3D linear elastic (N, mm), every column, girder, gridline and infill beam; rigid diaphragms; fixed bases.'),
        ('Connections', 'Steel shear tabs as rotational springs k_θ = 2 EI/L (range 0.5–5); moment frames fully rigid; glulam knife-plate hangers 500 kNm/rad (range 500–2000); T2 CLT minor direction pinned at the column (lower bound) or continuous.'),
        ('Composite action', 'Steel floors composite in stiffness (S16 17.3.2 effective I, b_e = min(L/4, spacing), full shear connection; moment-frame girders 0.6 I_e + 0.4 I_s for hogging); strength checks use the bare steel. CLT and topping: longitudinal layers only, no composite gain with the topping.'),
        ('Construction sequence', 'Not modelled: all loads applied to the complete structure in one step (no staged dead load; column shortening differences are therefore included in the beam forces). Tension-only braces are installed snug after the dead load.'),
        ('Boundary conditions', 'Columns fixed at the foundation; C3 removed with a unit upward force at its top to get K_NS. The physical specimen is 3759 mm long (storey 3810 mm).'),
        ('Lateral walls (timber)', 'CLT shear walls as equivalent steel diagonals (stiffness assumed; C3 load and K_NS are insensitive); T2 wall lines carry gravity through vertical CLT strips. Wall connections and hold-downs not designed.')]),
]
json.dump(dict(head=HEAD, rows=ROWS, sections=SECTIONS), open('out/assumptions.json', 'w'), indent=1, ensure_ascii=False)
print('wrote out/assumptions.json,', len(ROWS), 'cases')
