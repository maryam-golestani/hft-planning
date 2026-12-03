"""C3 axial substructure stiffness vs storeys and connection stiffness (for the live tool)."""
import json
from model import c3_stiffness
SW = {'S01': (range(4, 15), [0.5, 1, 2, 3, 5]), 'S2': (range(3, 11), [0.49, 0.75, 1.0, 1.3]),
      'T01': (range(2, 9), [5e8, 1e9, 2e9]), 'T2': (range(3, 13), ['lower', 'upper'])}
out = {}
for key, (Ns, conns) in SW.items():
    out[key] = dict(N=list(Ns), conn=[str(c) for c in conns], K=[[round(c3_stiffness(key, N=n, conn=c)[0], 3) for c in conns] for n in Ns])
    print(key, out[key]['K'][0], out[key]['K'][-1])
json.dump(out, open('out/ksweep.json', 'w'))
