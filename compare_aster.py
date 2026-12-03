"""Compare OpenSees and Code_Aster: C3 axial stiffness and C3 axial force under dead load
(beam loads only, no column self-weight, DX/DY restrained at floors in both)."""
import json, re, os
import numpy as np
import openseespy.opensees as ops
from model import build, solve, c3_stiffness
def disp(f):
    rows = []
    for l in open(f):
        p = l.split()
        if not p or l.startswith('#') or p[0] == 'COOR_X': continue
        try: rows.append([float(v) for v in p[:6]])
        except ValueError: pass
    return rows
def tab(f):
    d = {}
    for l in open(f):
        m = re.match(r'(\w+)\s+([-0-9.E+]+)', l.strip())
        if m and m.group(1) != 'INTITULE': d[m.group(1)] = float(m.group(2))
    return d
out = {}
for key in ('S01', 'S2', 'T01', 'T2'):
    K_os = c3_stiffness(key)[0]
    R = build(key, cases=None)
    for t in R.nodes:
        if R.nodes[t][2] > 1: pass
    ops.timeSeries('Linear', 1); ops.pattern('Plain', 1, 1)
    for e in R.elems:
        if e['w'].get('D'): ops.eleLoad('-ele', e['tag'], '-type', '-beamUniform', 0.0, -e['w']['D'])
    solve(); ops.reactions()
    P_os = ops.nodeReaction(R.c3base, 3) / 1e3
    a, k = tab(f'aster/{key}_D.table'), tab(f'aster/{key}_K.table')
    out[key] = dict(K_os=K_os, K_aster=1.0 / k['C3TOP_DZ'], P_os=P_os, P_aster=a['C3BASE_RZ'] / 1e3, sum_aster=a['BASE_SUM'] / 1e3)
    # nodal vertical displacement under D at every grid node (mm), matched by coordinates
    fd = f'aster/{key}_D.disp'
    if os.path.exists(fd):
        bypos = {tuple(round(c) for c in R.nodes[t]): t for t in R.grid.values()}
        rows = []
        for x, y, z, dx, dy, dz in disp(fd):
            t = bypos.get((round(x), round(y), round(z)))
            if t is None or z < 1: continue
            rows.append([round(x / 1e3, 3), round(y / 1e3, 3), round(z / 1e3, 3), round(ops.nodeDisp(t, 3), 4), round(dz, 4)])
        if rows:
            d = np.array([r[4] - r[3] for r in rows]); ref = max(abs(r[3]) for r in rows)
            out[key]['disp'] = rows
            out[key]['disp_stats'] = dict(n=len(rows), max_abs=float(abs(d).max()), rms=float(np.sqrt((d ** 2).mean())), ref=ref)
            out[key]['c3'] = [R.nodes[R.c3][0] / 1e3, R.nodes[R.c3][1] / 1e3]
    print(key, {x: (round(v, 2) if isinstance(v, float) else v) for x, v in out[key].items() if x not in ('disp',)})
json.dump(out, open('out/aster_compare.json', 'w'))
