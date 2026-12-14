"""Replace the 'Mass timber, braced (to be designed)' rows of the tool's Test matrix options table with the designed
timber braced frames (out/timber_<key>.json).    python timber_rows.py"""
import json, re

KEYS = [('TA4_P', '4 × 4 bays of 6 m (steel-frame geometry), chevrons in the middle half of each facade'),
        ('TA4_C', 'same + chevrons in the two bays beside C3 (timber twin of steel S1W)'),
        ('TB8_3200_P', '8 × 8 bays of 3.2 m (25.6 m plan), chevrons in the middle half of each facade'),
        ('TB8_3200_C', 'same + chevrons in the two bays beside C3'),
        ('TB8_3600_C', '8 \u00d7 8 bays of 3.6 m (28.8 m plan), chevrons in the middle half of each facade + the two bays beside C3 (load matched to TB8_3200_P)')]


def row(key, scen):
    r = json.load(open(f'out/timber_{key}.json')); c = r['C3']; f = r.get('fire') or {}
    end = (f"{f['fail']['t']:.0f} min (residual section buckles)" if f.get('fail') else '&gt; 180 min') + (f"; F &lt; 50% P₀ at {f['t50']:.0f}" if f.get('t50') else '')
    dc = r.get('ductile_conn') or {}
    nmax = max((v['n'] for v in dc.values() if v), default=0)
    status = []
    if not r['converged']: status.append('design not converged')
    status.append('Winnipeg (SC1); ductile dowel connections, up to %d dowels per brace end' % nmax if dc else 'connections not checked')
    if r['storeys'] > 4: status.append('42 m = NBC 2020 EMTC limit; dynamic wind Cg %.2f' % max(w['Cg'] for w in r['wind'].values()))
    cls = '' if r['converged'] else 'warn'
    return (f'<tr class="{cls}"><td><b>{key}</b></td><td>Wpg</td><td class="l">{scen}; C3 = Masoud’s glulam 297×298 '
            f'(K<sub>PS</sub> {r["Kps"]:.0f} kN/mm); {r["storeys"]} × 3.5 m</td><td>{r["storeys"]}</td><td>EMTC</td><td>{c["ratio"]:.2f}</td><td>{c["P0_Cu"]:.2f}</td>'
            f'<td>{r["beta"]:.3f}</td><td>{r["K"]:.1f}</td><td>{c["P0"]:,.0f}</td><td>1.00 at 0 (sheds only)</td><td>{end}</td>'
            f'<td class="l">{"; ".join(status)}</td></tr>')


html = open('../hfp-tool-draft.html').read()
start = html.index('<tr class="grp"><td colspan="13">Mass timber')
end = html.index('</table>', start)
rows = ['<tr class="grp"><td colspan="13">Mass timber braced frames, office (CUrisk O12-CLT construction), C3 = glulam 297×298 on the main floor</td></tr>']
rows += [row(k, s) for k, s in KEYS]
rows.append('<tr class="warn"><td><b>T2</b> (Masoud)</td><td>Wpg</td><td class="l">his 11-storey glulam + CLT shear walls (not braced)</td><td>11</td><td>1</td><td>0.96</td><td>—</td><td>0.13</td><td>34.9</td><td>582</td><td>—</td><td>135 min (EN)</td><td class="l">his design, not rechecked; CLT platform shear walls are limited to 30 m in SC1 (NBC Table 4.1.8.9), T2 is 41.9 m</td></tr>')
html = html[:start] + ''.join(rows) + html[end:]
open('../hfp-tool-draft.html', 'w').write(html)
print('timber rows written')
