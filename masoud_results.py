"""Summary of Masoud's own results for his layouts (masoud-adelzadeh/hft-planning, main), to compare with the same
geometry designed here by designs.py (keys M_S1W ... M_S2E, see model.MASOUD).

    python masoud_results.py PATH_TO_HIS_CLONE   -> out/masoud_results.json

Taken from his out/braced_c3.json (S1W ... E2, S2E), out/ambient_S2.json and out/fire.json (S2):
K_sub (kN/mm), beta = K / k_c, fire load P0 (kN), C3 utilization under 1.25D+1.5L+1.0S as his tool shows it
(axial only), hybrid-test failure time with EN heating (linear and nonlinear restraint; None = no failure by
180 min), and his brace sections per line and storey group (c = gridline C, px / py = perimeter).
"""
import json, os, subprocess, sys

src = sys.argv[1] if len(sys.argv) > 1 else '../upstream/masoud'
o = lambda f: json.load(open(os.path.join(src, 'out', f)))
try:
    commit = subprocess.run(['git', '-C', src, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
except OSError:
    commit = ''
B = o('braced_c3.json')
out = {'_source': dict(repo='masoud-adelzadeh/hft-planning', commit=commit)}
for k, v in B.items():
    fire = {r['spring']: r['t_end'] for r in v['runs'] if r.get('heat') == 'en'}
    br = {n: x['sec'] for n, x in v['design'].get('braces', {}).items()}
    out['M_' + k] = dict(key=k, layout=v['layout'], site=v['site'], K=round(v['K'], 1), beta=round(v['beta'], 3),
                         P0=round(v['P0']), eta=round(v['eta_ambient'], 3), fire=fire, braces=br)
a = o('ambient_S2.json'); f = next(r for r in o('fire.json')['S2']['runs']
                                   if abs(r['K'] - a['Kc3']) < 1e-6 and r['load'] == 'D+0.25L+0.25S')
out['M_S2'] = dict(key='S2', layout='moment frame', site='Winnipeg', K=round(a['Kc3'], 1),
                   beta=round(a['Kc3'] / f['kc'], 3), P0=round(f['P0']), eta=round(a['c3']['C2 1.25D+1.5L+1.0S']['u'], 3),
                   fire={'linear': f['t_end']}, braces={})
a = o('ambient_S01.json'); f = next(r for r in o('fire.json')['S1']['runs']
                                    if abs(r['K'] - a['Kc3']) < 1e-6 and r['load'] == 'D+0.25L+0.25S')
out['M_S01'] = dict(key='S01', layout='perimeter bracing only', site='Winnipeg', K=round(a['Kc3'], 1),
                    beta=round(a['Kc3'] / f['kc'], 3), P0=round(f['P0']), eta=round(a['c3']['C2 1.25D+1.5L+1.0S']['u'], 3),
                    fire={'linear': f['t_end']}, braces={})
os.makedirs('out', exist_ok=True)
json.dump(out, open('out/masoud_results.json', 'w'), indent=1)
print({k: (v['K'], v['P0'], v['eta'], v['fire']) for k, v in out.items() if k[0] != '_'})
