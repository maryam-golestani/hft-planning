"""1 h FRR check: S0 (W310x97) and T0 (glulam 297x298), unrestrained (K = 0), ISO 834 / CAN/ULC-S101,
one layer 15.9 mm Type X gypsum (steel also with two layers, the 12-storey design; checked against 2 h). Loads: D+L, the S101 Appendix C test load Pr/alpha with alpha = (1.25r+1.5)/(r+1), r = D/L,
and the reference fire load D+0.25L+0.25S. Both section thermal analyses (EN simplified, heat.py). Writes out/frr_1h.json.
    python frr_1h.py
"""
import sys, json
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import fire
__import__("os").chdir(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))
out = {}
amb = {k: json.load(open(f'out/ambient_{k}.json')) for k in ('S01', 'T01')}
def unit(c3):
    D = c3['C1 1.4D']['P'] / 1.4; F1 = c3['Fire D+0.25L+0.25S']['P']; F2 = c3['Fire D+0.5L+0.25S']['P']; L = (F2 - F1) / .25; S = (F1 - D - .25 * L) / .25
    return D, L, S
for case, key, mat in (('S0', 'S01', 'steel'), ('T0', 'T01', 'timber')):
    c3 = amb[key]['c3']; D, L, S = unit(c3); c2 = c3['C2 1.25D+1.5L+1.0S']; Pr = c2['P'] / c2['u']
    r = D / L; alpha = (1.25 * r + 1.5) / (r + 1)
    loads = {'D+L': D + L, 'S101 App. C test load Pr/alpha': Pr / alpha, 'D+0.25L+0.25S (reference)': D + .25 * L + .25 * S}
    out[case] = dict(D=D, L=L, S=S, Pr=Pr, r=r, alpha=alpha, runs=[])
    for hm in ('en', 'ht'):
        fire.HEAT = hm
        for nl in ((1, 2) if mat == 'steel' else (1,)):   # steel: one layer, and two layers as in the 12-storey buildings (M 2026-12-04)
            for lab, P in loads.items():
                res = fire.steel_hybrid(P, 0.0, layers=nl) if mat == 'steel' else fire.timber_hybrid(P, 0.0)
                c = res['crit']; ts = [v for k, v in c.items() if v is not None and k != 'buckling']
                out[case]['runs'].append(dict(heat=hm, layers=nl, load=lab, P=round(P, 1), ratio=round(P / Pr, 3), crit=c, end=min(ts) if ts else None))
                print(case, hm, nl, lab, round(P), c, flush=True)
json.dump(out, open('out/frr_1h.json', 'w'), indent=1)
