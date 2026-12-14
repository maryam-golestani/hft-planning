"""One table for every option: Masoud's latest cases (masoud/main data/hfp-data.js, blue rows) merged into the
'All options' table of the tool's Test matrix options section.    python mtx_all.py /tmp/hd.json"""
import json, re, sys

hd = json.load(open(sys.argv[1]))
BC, FI = hd['braced_c3.json'], hd['fire.json']
KPS_S, KPS_T = 654.4, 242.5            # Masoud's EA/L of the specimens
CU_S, CU_T_HIS = 3484.0, 1542.0         # unfactored buckling resistance, his storey height 3.81 m


def gov(key):
    a = hd[f'ambient_{key}.json']['c3']
    u, n = max((v['u'], n) for n, v in a.items() if not n.startswith('Fire'))
    n = re.sub(r'^C\d+\s+', '', n); n = re.sub(r'\s*\(.*\)$', '', n)
    return u, n


def lin(runs, K=None):
    for r in runs:
        if r.get('spring', 'linear') == 'linear' and r.get('heat', 'en') == 'en' and r['load'] == 'D+0.25L+0.25S' and \
                (K is None or abs(float(r['K']) - K) < 0.05):
            return r


def row(name, site, scen, st, gyp, beta, eta, g, p0, fmax, tpk, cu, end, status):
    pk = f'{fmax / cu:.2f} at {tpk:.0f}' if tpk else f'{fmax / cu:.2f} at 0 ({"standard test" if beta == 0 else "no expansion; sheds load"})'
    return (f'<tr class="mas"><td><b>{name}</b> <span class="who">Masoud</span></td><td>{site}</td><td class="l">{scen}</td><td>{st}</td><td>{gyp}</td>'
            f'<td>{beta:.3f}</td><td>{eta:.2f}</td><td class="l">{g}</td><td>{p0 / cu:.2f}</td><td>{pk}</td><td>{p0:,.0f}</td><td>{end}</td><td class="l">{status}</td></tr>')


def endtxt(r):
    f = r.get('fail')
    if f and f != 'None':
        f = eval(f) if isinstance(f, str) else f
        return f"{f['t']:.0f} min"
    return '&gt; 180 min'


def braced(key, scen, site, st, status):
    v = BC[key]; r = lin(v['runs']); u, g = gov(key)
    h = r['hist']; m = max(h, key=lambda x: x['F'])
    return row(key, site, scen, st, 2, v['K'] / KPS_S, u, g, v['P0'], m['F'], m['t'], CU_S, endtxt(r), status)


def fj(case, key, scen, site, st, gyp, K, mat, status):
    v = FI[case]; r = lin(v['runs'], K); u, g = gov(key)
    m = max(r['hist'], key=lambda x: x['F'])
    cu = CU_S if mat == 's' else CU_T_HIS
    tpk = m['t'] if m['F'] > float(v['P0']) * 1.001 else 0
    return row(case, site, scen, st, gyp, K / (KPS_S if mat == 's' else KPS_T), u, g, float(v['P0']), m['F'], tpk, cu, endtxt(r), status)


MAS = {
    'Moment frame': [
        fj('S2', 'S2', 'his 6-storey moment frame, all gridlines moment-connected', 'Wpg', 6, 1, 70.525, 's',
           'his η is a gravity-level check; our full check with dynamic wind gives 0.995 (M_S2)'),
        braced('S2E', 'his Type LD MRF for Vancouver seismic, C3 gridlines outside the SFRS', 'Van', 6,
               'his design, not rechecked').replace('<td>2</td>', '<td>1</td>', 1)],
    'low restraint': [
        fj('S0', 'S01', 'his standard furnace test of the S0/S1 load (no restraint)', 'Wpg', 12, 2, 0.0, 's', 'standard test (β = 0)'),
        fj('S1', 'S01', 'his 12-storey braced building, perimeter chevrons only', 'Wpg', 12, 2, 15.104, 's',
           'C3 over capacity (1.02) — 10 storeys fixes it (M_S01_10)'),
        braced('W1', 'his physical braced hybrid test: tension-only X braces in the gridline-C end bays', 'Wpg', 12,
               'C3 over capacity (1.01)')],
    'high restraint': [
        braced('S1W', 'his chevrons beside C3 (wind)', 'Wpg', 12, 'dropped by him as a duplicate; meets code (our M_S1W)'),
        braced('S1V', 'his V braces into C3’s top', 'Wpg', 12, 'dropped by him as a duplicate; meets code (our M_S1V)'),
        braced('W2', 'his tension-only diagonals into C3’s top', 'Wpg', 12, 'C3 over capacity (1.02)'),
        braced('S1E', 'his chevrons beside C3, Type LD CBF (Vancouver)', 'Van', 12,
               'capacity design on C3 only; C3 Class 3 in a braced bay'),
        braced('E1', 'his diagonals into C3’s top, Type LD CBF (Vancouver)', 'Van', 12, 'dropped by him as a duplicate'),
        braced('E2', 'his Type D EBF, links beside C3 (Vancouver)', 'Van', 12, 'his design, not rechecked')],
    'Mass timber': [
        fj('T0', 'T01', 'his standard furnace test, glulam 4-storey (no restraint)', 'Wpg', 4, 1, 0.0, 't', 'standard test (β = 0)'),
        fj('T1', 'T01', 'his 4-storey glulam girders + CLT + topping, CLT shear walls, 6 m bays', 'Wpg', 4, 1, 7.83, 't',
           'his design, not rechecked (η 0.99)'),
        fj('T2', 'T2', 'his 11-storey point-supported CLT, 3 × 4 m grid, CLT shear walls', 'Wpg', 11, 1, 34.943, 't',
           'CLT shear walls limited to 30 m (NBC 2020 Table 4.1.8.9); T2 is 41.9 m')],
}

HTML = '../hfp-tool-draft.html'
h = open(HTML).read()
i0 = h.index('<h3>All options</h3>')
t0 = h.index('<table class="mtx">', i0); t1 = h.index('</table>', t0)
tab = h[t0:t1]
# drop the old hand-written T2 row (now from his data) and any earlier merge
tab = re.sub(r'<tr class="warn"><td><b>T2</b> \(Masoud\).*?</tr>', '', tab, flags=re.S)
tab = re.sub(r'<tr class="mas">.*?</tr>', '', tab, flags=re.S)
for grp, rows in MAS.items():
    m = re.search(r'<tr class="grp"><td colspan="13">[^<]*' + re.escape(grp) + r'[^<]*</td></tr>', tab)
    tab = tab[:m.end()] + ''.join(rows) + tab[m.end():]
tab = tab.replace('Moment frame, 6 storeys, 1 layer (C3 W310×97)', 'Steel moment frames, 6 storeys, 1 layer (C3 W310×97)')
h = h[:t0] + tab + h[t1:]
h = h.replace('<h3>All options</h3>', '<h3>All options — Masoud’s cases (blue) and ours in one table</h3>', 1)
css = 'table.mtx tr.mas td{background:#e4eefc;color:#163a6b}table.mtx tr.mas td b{color:#0b3d91}table.mtx .who{font-size:11px;color:#2a5db0;font-weight:600}'
if 'tr.mas td' not in h:
    h = h.replace('</style>', css + '</style>', 1)
open(HTML, 'w').write(h)
print('merged', sum(len(v) for v in MAS.values()), 'Masoud rows')
