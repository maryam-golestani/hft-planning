"""Copy model results out/*.json -> data/ and bundle them into data/hfp-data.js,
so hfp-tool-draft.html also opens by double-click (file://).  Run after any model rerun:
    python make_datajs.py
"""
import json, os, shutil
here = os.path.dirname(os.path.abspath(__file__))
src, dst = os.path.join(here, 'out'), os.path.join(here, 'data')
os.makedirs(dst, exist_ok=True)
fs = ['ambient_S1W.json', 'ambient_S1E.json', 'ambient_S1V.json', 'ambient_S01.json', 'ambient_S2.json', 'ambient_T01.json', 'ambient_T2.json', 'fire.json', 'ksweep.json', 'aster_compare.json', 'fire_ht.json', 'heat.json', 'heat_compare.json', 'braced_c3.json',
      'designs.json', 'masoud_results.json'] + [f'ambient_{k}.json' for k in ('MF6_WPG', 'MF6_MTL', 'MF12_WPG', 'MF12_MTL', 'W1_6', 'W1_12',
                                                       'W2_6', 'W2_12', 'E1_6', 'E1_12', 'E2_6', 'E2_12',
                                                       'M_S01', 'M_S1W', 'M_S1E', 'M_S1V', 'M_W1', 'M_W2', 'M_E1', 'M_E2', 'M_S2', 'M_S2E')]
data = {}
for f in fs:
    if not os.path.exists(os.path.join(src, f)) and not os.path.exists(os.path.join(dst, f)):
        continue  # optional files (2D heat-transfer results)
    p = os.path.join(src, f) if os.path.exists(os.path.join(src, f)) else os.path.join(dst, f)
    if p != os.path.join(dst, f):
        shutil.copyfile(p, os.path.join(dst, f))
    data[f] = json.load(open(p))
open(os.path.join(dst, 'hfp-data.js'), 'w').write('window.HFP_DATA=' + json.dumps(data, separators=(',', ':')) + ';\n')
print('wrote', os.path.join(dst, 'hfp-data.js'))
