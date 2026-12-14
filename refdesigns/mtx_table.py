"""Run once on the old 13-column layout (it reads the old cells). Rebuild the 'All options' table of the tool's Test matrix options section with the columns:
stiffness ratio, design utilization, governing load combination, utilization at the start of the fire test (P0/Cu),
maximum utilization during the fire test (Fmax/Cu, from thermal expansion).    python mtx_table.py"""
import json, re

CU_STEEL, CU_TIMBER = 3484.0, 1600.0
D = json.load(open('out/designs.json'))
HTML = '../hfp-tool-draft.html'
html = open(HTML).read()

i0 = html.index('<h3>All options</h3>')
t0 = html.index('<table class="mtx">', i0); t1 = html.index('</table>', t0) + len('</table>')
rows = re.findall(r'<tr[^>]*>.*?</tr>', html[t0:t1], flags=re.S)


def cells(r):
    return re.findall(r'<td([^>]*)>(.*?)</td>', r, flags=re.S)


def combo_txt(c):
    c = re.sub(r'\s+[+-][XY]$', '', c.strip())
    return c.replace('C2w ', '').replace('C2 ', '').replace('C3 ', '').replace('C4s ', '').replace('C4 ', '').replace('C5 ', '').replace('C1 ', '')


hdr = ('<tr><th>Case</th><th>Site</th><th class="l">Scenario</th><th>Storeys</th><th>Gypsum</th>'
       '<th>K<sub>NS</sub>/K<sub>PS</sub><br>(stiffness ratio)</th><th>C3 utilization<br>in design (worst)</th>'
       '<th class="l">Load combination that governs</th><th>Utilization at start<br>of fire test, P₀/C<sub>u</sub></th>'
       '<th>Max utilization during<br>fire test, F<sub>max</sub>/C<sub>u</sub> (at min)</th><th>P₀ (kN)</th>'
       '<th>End of run</th><th class="l">Status</th></tr>')
out = [hdr]
for r in rows:
    if '<th' in r: continue
    if 'class="grp"' in r:
        out.append(re.sub(r'colspan="\d+"', 'colspan="13"', r)); continue
    c = cells(r); cls = re.search(r'<tr class="([^"]*)"', r); cls = cls.group(1) if cls else ''
    name = re.sub(r'<[^>]+>', '', c[0][1]).split()[0]
    txt = [x[1] for x in c]
    if name.startswith('T') and name != 'T2':                 # timber designs
        j = json.load(open(f'out/timber_{name}.json')); C3 = j['C3']
        beta, eta, gov = j['beta'], C3['ratio'], combo_txt(C3['gov'])
        if 'C1' in C3['gov']: gov += ' (K<sub>D</sub> 0.65, long-term)'
        p0cu = C3['P0'] / CU_TIMBER; P0 = C3['P0']
        fmax = f"{j['fire']['Fmax'] / CU_TIMBER:.2f} at 0 (no expansion; sheds load)"
        site, scen, st, gyp, end, status = txt[1], txt[2], txt[3], txt[4], txt[11], txt[12]
    elif name == 'T2':                                          # Masoud's, not rechecked
        site, scen, st, gyp = txt[1], txt[2], txt[3], txt[4]
        beta, eta, gov, p0cu, P0 = 34.9 / 260, 0.96, '1.25D+1.5L+1.0S (his)', 582 / CU_TIMBER, 582
        fmax = f'{582 / CU_TIMBER:.2f} at 0 (no expansion; sheds load)'; end, status = txt[11], txt[12]
    else:                                                       # steel
        e = D[name]; C3 = e['C3']
        site, scen, st, gyp = txt[1], txt[2], txt[3], txt[4]
        beta = float(txt[7]); eta = C3['ratio']; gov = combo_txt(C3['gov']['combo'])
        if gov[:2] == '27': gov = 'S16 ' + gov + ' (capacity design)'
        P0 = float(txt[9].replace(',', '')); p0cu = P0 / CU_STEEL
        m = re.match(r'([\d.]+) at (\d+)', txt[10]); pk, tpk = float(m.group(1)), m.group(2)
        fmax = f'{pk * P0 / CU_STEEL:.2f} at {tpk}'
        end, status = txt[11], txt[12]
    row = (f'<tr class="{cls}"><td><b>{name}</b>{c[0][1].split("</b>", 1)[1] if "</b>" in c[0][1] else ""}</td><td>{site}</td><td class="l">{scen}</td><td>{st}</td><td>{gyp}</td>'
           f'<td>{beta:.3f}</td><td>{eta:.2f}</td><td class="l">{gov}</td><td>{"—" if p0cu is None else f"{p0cu:.2f}"}</td>'
           f'<td>{fmax}</td><td>{P0:,.0f}</td><td>{end}</td><td class="l">{status}</td></tr>')
    out.append(row)

new = '<table class="mtx">' + ''.join(out) + '</table>'
html = html[:t0] + new + html[t1:]
open(HTML, 'w').write(html)
print(len(out) - 1, 'rows')
