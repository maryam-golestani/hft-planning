"""Plan symmetry of the lateral system about C3 (mirror about the X and Y lines through C3)."""
import json, model, run_designs as rd


def segs_sym(segs, xc, yc, tol=1.0):
    S = {tuple(sorted((tuple(round(v / tol) for v in a), tuple(round(v / tol) for v in b)))) for a, b in segs}
    out = {}
    for nm, f in (('mirror-x', lambda p: (2 * xc - p[0], p[1], p[2])), ('mirror-y', lambda p: (p[0], 2 * yc - p[1], p[2]))):
        M = {tuple(sorted((tuple(round(v / tol) for v in f(a)), tuple(round(v / tol) for v in f(b))))) for a, b in segs}
        out[nm] = (M == S)
    return out


def steel(key):
    rd.load_design(key)
    R = model.build(key, removed=True, cases={'Pc3': 1000.0})
    xc, yc, _ = R.nodes[R.c3]
    br = [(R.nodes[e['n1']], R.nodes[e['n2']]) for e in R.elems if e['kind'] == 'brace']
    lat = [(R.nodes[e['ends'][0]], R.nodes[e['ends'][1]]) for e in R.elems if e['kind'] == 'girder' and e.get('lat')]
    xs = sorted({p[0] for p in R.nodes.values()}); ys = sorted({p[1] for p in R.nodes.values()})
    return dict(braces=segs_sym(br, xc, yc) if br else None, mrf=segs_sym(lat, xc, yc) if lat else None,
                geometry=dict(x=round(xs[-1] - xc) == round(xc - xs[0]), y=round(ys[-1] - yc) == round(yc - ys[0])))


if __name__ == '__main__':
    D = json.load(open('out/designs.json')); out = {}
    for k in D:
        if k == 'steel_T': continue
        try: out[k] = steel(k)
        except Exception as ex: out[k] = str(ex)
        print(k, out[k], flush=True)
    json.dump(out, open('out/symmetry_steel.json', 'w'), indent=1)
