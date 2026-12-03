"""Compare section heating: EN simplified (fire.py) vs heat.py (own 2D FD) vs Code_Aster (aster_heat.py).
Reads out/fire.json (EN), out/heat.json (heat.py), aster/HT_steel.tmean and aster/HT_*.tline (Code_Aster).
Writes out/heat_compare.json: per minute steel mean temperature and glulam char depth from each source.
    python compare_heat.py
"""
import json, os
import numpy as np
import heat

dx = 0.0159 / 6


def rows(f):
    out = []
    if not os.path.exists(f):
        return out
    for l in open(f):
        p = l.split()
        if not p or l.startswith('#') or not p[-1][-1].isdigit():
            continue
        try:
            out.append([float(v) for v in p[-5:]] if len(p) >= 5 else [float(v) for v in p])
        except ValueError:
            pass
    return out


def char_line(pts, face):
    """pts: [(r, T)] along an axis from the centre; char depth = face - r(300 C)"""
    pts = sorted(p for p in pts if p[0] <= face + 1e-9)
    r = np.array([p[0] for p in pts]); T = np.array([p[1] for p in pts])
    if T[-1] < 300:
        return 0.0
    if T[0] >= 300:
        return face * 1000
    i = int(np.argmax(T >= 300))
    r300 = r[i - 1] + (300 - T[i - 1]) / (T[i] - T[i - 1]) * (r[i] - r[i - 1])
    return (face - r300) * 1000


def main():
    out = {'steel': {}, 'glulam': {}}
    en = json.load(open('out/fire.json')) if os.path.exists('out/fire.json') else None
    ht = json.load(open('out/heat.json')) if os.path.exists('out/heat.json') else None
    # steel
    s = out['steel']
    if en:
        s['en'] = [[x[0], x[2]] for x in en['steel_T']]
    if ht:
        s['ht'] = [[x['t'], x['T']] for x in ht['steel']]
    tm = rows('aster/HT_steel.tmean')
    if tm:
        s['aster'] = [[round(r[-2] / 60, 2), round(r[-1], 1)] for r in tm]
    # glulam: char depth
    g = out['glulam']
    if en:
        longest = max((r for k in ('T0', 'T1', 'T2') for r in en[k]['runs']), key=lambda r: r['hist'][-1]['t'])
        g['en'] = [[h['t'], h['dc']] for h in longest['hist']]
    if ht:
        g['ht'] = [[x['t'], x['dc']] for x in ht['glulam']]
    tl = []
    f = 'aster/HT_glulam.tline'
    if os.path.exists(f):
        for l in open(f):
            p = l.split()
            if len(p) == 5 and p[0] in ('LX', 'LY'):
                try:
                    tl.append((p[0], float(p[1]), float(p[2]), float(p[3]), float(p[4])))
                except ValueError:
                    pass
    if tl:
        xs = sorted({round(r[2], 6) for r in tl if r[0] == 'LX'})
        gdx = min(b - a for a, b in zip(xs, xs[1:]))          # mesh size of the Code_Aster run
        m, nx, ny, X, Y = heat.build('glulam', gdx)
        fx, fy = np.sum(m[:, 0] == 3) * gdx, np.sum(m[0, :] == 3) * gdx
        g['aster_dx_mm'] = round(gdx * 1000, 2)
        by = {}
        for name, t, x, y, T in tl:
            by.setdefault(round(t / 60, 2), {}).setdefault(name, []).append((x if name == 'LX' else y, T))
        g['aster'] = [[t, round((char_line(v['LX'], fx) + char_line(v['LY'], fy)) / 2, 1)]
                      for t, v in sorted(by.items()) if 'LX' in v and 'LY' in v]
    # summary at 30/60/90/120 min
    summ = {}
    for spec, d in out.items():
        for src, ser in d.items():
            if not isinstance(ser, list): continue
            dd = dict((round(a), b) for a, b in ser)
            summ.setdefault(spec, {})[src] = {t: dd.get(t) for t in (30, 60, 90, 120, 180)}
    out['summary'] = summ
    os.makedirs('out', exist_ok=True)
    json.dump(out, open('out/heat_compare.json', 'w'), separators=(',', ':'))
    for spec in summ:
        for src, v in summ[spec].items():
            print(spec, src, v)


if __name__ == '__main__':
    main()
