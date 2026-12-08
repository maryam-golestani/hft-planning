"""Substitution check: re-check a converged W310x107 design with the W310x97 specimen at C3.

The design keeps every section it converged with; only C3's section is swapped to the physical
W310x97 specimen, and designs.check_all runs once with no resizing. Because the W310x97 flange is
Class 3 (b/2t = 9.9 > 170/sqrt(350) = 9.09), the check reports two readings for seismic designs:
the pipeline's project convention (specimen taken as Class 2 in 27.2.3.2 / class limits) and the
plain fact that 27.2.3.1 is not met by the section itself. Results land in out/check97.json.

    python check97.py MW1_107 MW3_107 MFV_107 [...]
"""
import ast, json, sys
import model, designs
from designs import SEC
import s16

OUT = 'out/check97.json'


def as97(key):
    r = json.load(open(f'out/design_{key}.json'))
    sec = {k: {ast.literal_eval(a): b for a, b in r['sections'][k].items()}
           for k in ('col', 'beam', 'brace', 'chev', 'mfbeam') if k in r['sections']}
    sec['infill'] = r.get('infill', 'W310x33')
    if r.get('gird'): sec['gird'] = r['gird']
    b = model.BUILD[key]
    c3 = (b['nx'] // 2, b['ny'] // 2, 1)
    designed = sec['col'][c3]
    sec['col'][c3] = 'W310x97'
    res = designs.check_all(key, sec)
    c = res['C3']
    s97 = SEC['W310x97']
    out = dict(designed_c3=designed, ratio=c['ratio'], gov=c['gov'], Cr=c['Cr'],
               loads=c.get('axial_loads'),
               fails=[f for f in res['fails']],
               flange_class=s16.w_class(s97, (c['gov'] or {}).get('Cf', 0) * 1e3),
               note='W310x97 flange b/2t = 9.9 > 9.09: Class 3, so 27.2.3.1 (Class 1/2 MD MRF column) '
                    'is not met by the section itself; ratios above take the specimen as Class 2 '
                    '(project convention)' if res.get('clause27') else
                    'SC0 / wind-governed: no Clause 27 column class limit applies; W310x97 checked '
                    'with its own Class 3 (S-based) resistances')
    return out


if __name__ == '__main__':
    keys = sys.argv[1:] or ['MW1_107', 'MW3_107', 'MFV_107']
    try:
        allout = json.load(open(OUT))
    except Exception:
        allout = {}
    for key in keys:
        o = as97(key)
        allout[key] = o
        print(key, 'designed', o['designed_c3'], '-> as W310x97: eta', o['ratio'],
              'gov', (o['gov'] or {}).get('combo'), 'fails', o['fails'], flush=True)
    json.dump(allout, open(OUT, 'w'), indent=1)
