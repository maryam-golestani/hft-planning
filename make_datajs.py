"""Copy model results out/*.json -> data/ and bundle them into data/hfp-data.js,
so hfp-tool-draft.html also opens by double-click (file://).  Run after any model rerun:
    python make_datajs.py
"""
import json, os, shutil
here = os.path.dirname(os.path.abspath(__file__))
src, dst = os.path.join(here, 'out'), os.path.join(here, 'data')
os.makedirs(dst, exist_ok=True)
fs = ['ambient_S1W.json', 'ambient_S1E.json', 'ambient_S1V.json', 'ambient_W1.json', 'ambient_W2.json', 'ambient_E1.json', 'ambient_E2.json', 'ambient_S2E.json', 'lateral.json', 'ambient_S01.json', 'ambient_S2.json', 'ambient_T01.json', 'ambient_T2.json', 'fire.json', 'ksweep.json', 'aster_compare.json', 'fire_ht.json', 'heat.json', 'heat_compare.json', 'braced_c3.json', 'frr_1h.json', 'assumptions.json', 'ambient_S2E_R.json', 'design_summary.json', 'refdesigns.json', 'ambient_MFP_66.json', 'ambient_MFP_65.json', 'ambient_MF6_WPG.json', 'ambient_MFU_65.json', 'ambient_MFC_66.json', 'ambient_MFC_65.json', 'ambient_MFV_107.json', 'ambient_MW1_107.json', 'ambient_MW3_107.json']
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
