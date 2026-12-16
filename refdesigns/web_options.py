"""Rebuild the tool's Test matrix options section from HFT_all_options.xlsx (the single source), in the user's column order,
with the cases she selected on top.    python web_options.py HFT_all_options.xlsx"""
import html as H, re, sys
import openpyxl

XL = sys.argv[1]
wb = openpyxl.load_workbook(XL, data_only=True)

# her selection (chat 2026-12-14): moment frame MF6_WPG or MFC_65, then the in-between MFC_66_7;
# braced S0 and W2 (Masoud's) — W2 fails our recheck, so its code-compliant fix M_W2_10K2 is listed with it;
# mass timber matched to W2 (stiffness ratio ~0.2): TA4_D3_G645, and the T2 redesign with 6 m bays T2V_D8_3900_6000
SELECTED = [('Moment frame', ['MF6_WPG', 'MFC_65', 'MFC_66_7']),
            ('Braced steel', ['S0', 'W2', 'M_E1R_73_7']),
            ('Mass timber', ['TAV_R_5400_6000', 'TS6_PO_4850_6000', 'TS6_RO_4500_6000', 'TS11_PO_3400_6000', 'TS11_RO_3900_6000', 'TS12_PO_3250_6000', 'TS12_RO_3650_6000'])]
NOTE = {'S0': 'your pick — standard test of the S0/S1 load (no restraint); C3 2.3 % over in design (grade B)',
        'W2': 'your pick — fails our full recheck (C3 1.24, wind into C3’s top), grade D',
        'M_W2_10K2': 'code-compliant fix of W2 (10 storeys, diagonals from storey 2): same stiffness ratio',
        'M_E1R_73_7': 'redesign you asked for: full-height braces, stiffness ratio ≈ 0.2, start of fire ≈ 0.6',
        'MF6_WPG': 'your pick', 'MFC_65': 'your pick', 'MFC_66_7': 'in-between moment frame you asked for',
        'TAV_R_5400_6000': 'your earlier pick — glulam braces, now outside your rule (mass timber braced only by steel bracing or concrete walls)',
        'TS6_PO_4850_6000': 'NEW 6-storey steel-braced (21.3 m), 4.85 m bays beside C3, 6 m elsewhere; C3 not engaged',
        'TS6_RO_4500_6000': 'NEW 6-storey steel-braced (21.3 m), 4.5 m bays beside C3 with reversed diagonals, 6 m elsewhere',
        'TS11_PO_3400_6000': 'NEW 11-storey steel-braced (41.9 m), 3.4 m bays beside C3, 6 m elsewhere; C3 not engaged',
        'TS11_RO_3900_6000': 'NEW 11-storey steel-braced (41.9 m), 3.9 m bays beside C3 with reversed diagonals, 6 m elsewhere',
        'TS12_PO_3250_6000': 'NEW 12-storey steel-braced (41.98 m), 3.25 m bays beside C3, 6 m elsewhere; C3 not engaged',
        'TS12_RO_3650_6000': 'NEW 12-storey steel-braced (41.98 m), 3.65 m bays beside C3 with reversed diagonals, 6 m elsewhere',
        'TS4_R_6200': 'NEW per your rule — steel HSS bracing, full height: stiffness ratio 0.25, start of fire 0.44 (glulam cap)',
        'TC4_WPCB-W610x140_7000': 'NEW per your rule — concrete shear walls + W610×140 over C3 fixed into the walls: stiffness ratio 0.21, start of fire 0.42',
        'TA4_D3_G645': 'timber matched to W2 (4 storeys)', 'T2V_D8_3900_6000': 'Masoud’s T2 redesigned to code, 6 m bays, 3.9 m beside C3'}

# her column order, then the rest
ORDER = ['Case', 'By', 'Design-criteria grade (A–D)', 'Stiffness ratio K_NS/K_PS', 'C3 utilization in design (worst)',
         'Gravity-only utilization (1.25D+1.5L+1.0S)', 'Utilization at start of fire P0/Cu', 'Max utilization during fire Fmax/Cu',
         'Time of Fmax (min)', 'End of run', 'K_NS (kN/mm)', 'Governing load combination', 'P0 = D+0.25L+0.25S (kN)', 'Storeys', 'Bays',
         'Gypsum layers on C3', 'Site', 'Scenario', 'Status / notes', 'Why this grade']
SHORT = {'Design-criteria grade (A–D)': 'Grade', 'Stiffness ratio K_NS/K_PS': 'K<sub>NS</sub>/K<sub>PS</sub>',
         'C3 utilization in design (worst)': 'C3 utilization in design', 'Gravity-only utilization (1.25D+1.5L+1.0S)': 'Gravity-only utilization',
         'Utilization at start of fire P0/Cu': 'Start of fire P₀/C<sub>u</sub>', 'Max utilization during fire Fmax/Cu': 'Max during fire F<sub>max</sub>/C<sub>u</sub>',
         'Time of Fmax (min)': 'Time of F<sub>max</sub> (min)', 'K_NS (kN/mm)': 'K<sub>NS</sub> (kN/mm)', 'P0 = D+0.25L+0.25S (kN)': 'P₀ (kN)',
         'Gypsum layers on C3': 'Gypsum'}
FMT = {'Stiffness ratio K_NS/K_PS': '{:.3f}', 'C3 utilization in design (worst)': '{:.2f}', 'Gravity-only utilization (1.25D+1.5L+1.0S)': '{:.2f}',
       'Utilization at start of fire P0/Cu': '{:.2f}', 'Max utilization during fire Fmax/Cu': '{:.2f}', 'Time of Fmax (min)': '{:.0f}',
       'K_NS (kN/mm)': '{:.1f}', 'P0 = D+0.25L+0.25S (kN)': '{:,.0f}'}
WRAP = {'Scenario', 'Status / notes', 'Why this grade', 'Governing load combination'}


def sheet_rows(name):
    ws = wb[name]; rows = list(ws.iter_rows(values_only=True)); hdr = list(rows[0])
    out = []
    for r in rows[1:]:
        if r[1] is None: out.append(('grp', r[0]))
        else: out.append(('row', dict(zip(hdr, r))))
    return out


def cell(k, v):
    if v is None: v = ''
    elif k in FMT and isinstance(v, (int, float)): v = FMT[k].format(v)
    else: v = H.escape(str(v))
    return f'<td class="l">{v}</td>' if k in WRAP else f'<td>{v}</td>'


def tr(d, extra=''):
    case = str(d['Case']); key = case.split(' ')[0]
    cls = ['mas'] if d['By'] == 'Masoud' else []
    if d['Design-criteria grade (A–D)'] in ('C', 'D'): cls.append('red')
    tds = []
    for k in ORDER:
        if k == 'Case':
            tds.append(f'<td class="l"><b>{H.escape(key)}</b>' + (f' <span class="who">{H.escape(case[len(key):].strip())}</span>' if case != key else '')
                       + (f'<br><span class="pick">{H.escape(extra)}</span>' if extra else '') + '</td>')
        elif k == 'Design-criteria grade (A–D)':
            g = d[k]; tds.append(f'<td class="g g{g}">{g}</td>')
        else:
            tds.append(cell(k, d.get(k)))
    return f'<tr class="{" ".join(cls)}">' + ''.join(tds) + '</tr>'


def table(rows, extra=None):
    th = ''.join(f'<th>{SHORT.get(k, H.escape(k))}</th>' for k in ORDER)
    body = []
    for kind, v in rows:
        if kind == 'grp': body.append(f'<tr class="grp"><td colspan="{len(ORDER)}">{H.escape(str(v))}</td></tr>')
        else: body.append(tr(v, (extra or {}).get(str(v['Case']).split(' ')[0], '')))
    return f'<div class="scroll"><table class="mtx"><tr>{th}</tr>' + ''.join(body) + '</table></div>'


sym = sheet_rows('Symmetric designs'); asym = sheet_rows('Asymmetric (moved)')
bykey = {str(v['Case']).split(' ')[0]: v for k, v in sym + asym if k == 'row'}
sel = []
for g, keys in SELECTED:
    sel.append(('grp', g))
    for k in keys:
        if k in bykey: sel.append(('row', bykey[k]))

css = ('table.mtx tr.mas td{background:#e4eefc}table.mtx tr.red td{color:#c0262d}table.mtx .who{font-size:11px;color:#2a5db0;font-weight:600}'
       'table.mtx .pick{font-size:11px;color:#6b4e00;font-weight:600}table.mtx td.g{font-weight:700;text-align:center}'
       'table.mtx td.gA{background:#c6efce!important;color:#000!important}table.mtx td.gB{background:#fff2cc!important;color:#000!important}'
       'table.mtx td.gC{background:#f8cbad!important;color:#000!important}table.mtx td.gD{background:#ff8b8b!important;color:#000!important}')

section = f'''
<div class="wrap">
<h2 class="ctog">Test matrix options (updated 2026-12-15)</h2>
<p class="note">Same content as <code>refdesigns/HFT_all_options.xlsx</code> (generated from it). Columns in your order: case, by, grade, stiffness ratio, C3 utilization in design, gravity-only utilization, utilization at the start of the fire, maximum during the fire, its time, end of run, then the details. Blue rows are Masoud’s cases; red text = grade C or D (not up to the design criteria in a significant way). Grade: A fully meets NBC 2020 + CSA S16-24 / O86:24 · B C3 over by ≤ 5 % · C over 5–15 %, a code requirement not met although strength is fine, or not converged · D over by more than 15 %, a code limit exceeded, or not usable. C<sub>u</sub> (no φ): 3484 kN for the W310×97; 1600 kN for our glulam at 3.5 m, 1542 kN at 3.81 m.</p>
<h3>Your selection</h3>
{table(sel, NOTE)}
<h3>All symmetric options</h3>
{table(sym)}
<details style="margin-top:14px"><summary><b>Asymmetric designs (moved out of the main list)</b></summary>{table(asym)}</details>
</div>
'''

p = '../hfp-tool-draft.html'
h = open(p).read()
i = h.index('id="mtxsec"'); s0 = h.rfind('<section', 0, i); s1 = h.index('>', s0) + 1; e = h.index('</section>', s1)
h = h[:s1] + section + h[e:]
if 'td.gA{' not in h: h = h.replace('</style>', css + '</style>', 1)
open(p, 'w').write(h)
print('selected rows', sum(1 for k, _ in sel if k == 'row'), 'symmetric', sum(1 for k, _ in sym if k == 'row'), 'asym', sum(1 for k, _ in asym if k == 'row'))

# also put the selection at the top of the Design summary section (between markers, so reruns replace it)
h = open(p).read()
blk = ('<!--SEL-START--><h3>Selected designs (your picks)</h3>'
       '<p class="note">Your selection for the test matrix, in your column order (from <code>refdesigns/HFT_all_options.xlsx</code>). '
       'W2 fails our full recheck (grade D), so its code-compliant fix M_W2_10K2 is listed under it. Masoud’s cases in blue; red = grade C or D.</p>'
       + table(sel, NOTE) + '<h3>All cases (Masoud’s design-summary tool)</h3><!--SEL-END-->')
if '<!--SEL-START-->' in h:
    a = h.index('<!--SEL-START-->'); b = h.index('<!--SEL-END-->') + len('<!--SEL-END-->'); h = h[:a] + blk + h[b:]
else:
    i = h.index('<h2>Design summary</h2>'); j = h.index('</p>', i) + 4
    h = h[:j] + blk + h[j:]
open(p, 'w').write(h)
print('design summary updated')
