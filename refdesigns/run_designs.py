"""OpenSees + EN 1993-1-2 runs for the reference designs of designs.py (no Code_Aster, no heat.py).

For each design key (MF6_WPG ... E2_12):
  1. register the designed sections (out/design_<key>.json) in model.py
  2. ambient.analyse -> out/ambient_<key>.json (unit cases, combinations, C3 loads, K_sub = Kc3, viewer geometry)
  3. braced designs: pushover of the building without C3 (nonlinear braces) -> backbone spring
  4. fire.steel_hybrid with EN heating (1 h board, 15.9 mm Type X), P0 = D + 0.25L + 0.25S (unreduced L):
     linear K_sub, and for braced designs also the nonlinear spring
Writes out/designs.json (summary for the web tool).

    python run_designs.py [key ...]
"""
import ast, json, os, sys
import model, designs, ambient, fire, braced_c3

REF = 'Fire D+0.25L+0.25S'


def load_design(key):
    r = json.load(open(f'out/design_{key}.json'))
    sec = {k: {ast.literal_eval(a): b for a, b in r['sections'][k].items()}
           for k in ('col', 'beam', 'brace', 'chev', 'mfbeam') if k in r['sections']}
    sec['infill'] = r.get('infill', 'W310x33')
    if r.get('gird'): sec['gird'] = r['gird']
    designs.register(key, sec)
    model.BRSKIP[key] = set()
    return r


def summary(key, r, amb):
    mem = r['members']
    worst = {}
    for m in mem.values():
        k = m['kind']
        if m['ratio'] > worst.get(k, (0,))[0]:
            worst[k] = (m['ratio'], m['sec'], (m.get('gov') or {}).get('combo'))
    c3 = r['C3']
    return dict(key=key, site=r['site'], system=r['system'], SC=r['SC'], clause27=r['clause27'], N=amb['N'],
                RdRo=r['RdRo'], periods=r['periods'], esfp=r['esfp'], drift=r['drift'], U2=dict(seis=r['U2_max_seis'], wind=r['U2_max_wind']),
                converged=r['converged'], fails=r['fails'], note_B=r.get('note_B'), RBS=r.get('RBS'),
                C3=dict(ratio=c3['ratio'], gov=c3['gov'], Cr=c3['Cr'], llr=c3['llr'], loads=c3['axial_loads']),
                worst={k: dict(ratio=v[0], sec=v[1], combo=v[2]) for k, v in worst.items()},
                sections=r['sections'], infill=r.get('infill'), capacity_keys=list((r.get('capacity') or {}).keys()),
                capacity=r.get('capacity'), tension_only=r.get('tension_only_removed') is not None,
                Kc3=round(amb['Kc3'], 2), P0=round(amb['c3'][REF]['P'], 1),
                P0_code=round(amb['c3']['Fire D+0.5L+0.25S']['P'], 1), wind_drift_amb=amb['drift'])


def layers_for(key):
    """Type X layers on C3: 2 (31.8 mm board, 24 min delay, Masoud's LAYERS12 convention) for the 12-storey steel
    buildings, 1 for the 6-storey moment frames."""
    return 2 if model.BUILD[key]['N'] >= 10 else 1   # 6-storey braced twins get 1 layer like the moment frames


def fire_runs(key, P0, K, braced):
    runs = []
    nl = layers_for(key); tk = dict(d_p=15.9e-3 * nl, t_delay=12.0 * nl)
    r = fire.steel_hybrid(P0, K, **tk); r.update(K=K, spring='linear', layers=nl); runs.append(r)
    if braced:
        try:
            curve = braced_c3.pushover(key, P0)
        except RuntimeError as ex:      # e.g. the building without C3 cannot carry the fire load (W2_12)
            print(key, 'pushover failed:', ex, flush=True); curve = None
        if curve:
            bb = braced_c3.backbone(curve)
            r = fire.steel_hybrid(P0, K, spring=bb, **tk); r.update(K=K, spring='nonlinear', backbone=bb, pushover=curve, layers=nl); runs.append(r)
    return finish(runs, P0)


def finish(runs, P0):
    for r in runs:
        h = r['hist']; Fm = max(x['F'] for x in h)
        r.update(P0=P0, Fmax=Fm, t_peak=h[[x['F'] for x in h].index(Fm)]['t'],
                 t50=next((x['t'] for x in h if x['F'] < 0.5 * P0), None), t_end=r['fail']['t'] if r['fail'] else None)
    return runs


def ht_runs(keys):
    """add the linear-spring hybrid test with 2D heat transfer (heat.py) to out/designs.json as 'fire_ht'
    (the overview table plots it against the EN run)"""
    path = 'out/designs.json'; out = json.load(open(path)); fire.HEAT = 'ht'
    for key in keys or [k for k in out if k != 'steel_T']:
        s = out[key]
        r = fire.steel_hybrid(s['P0'], s['Kc3']); r.update(K=s['Kc3'], spring='linear')
        s['fire_ht'] = finish([r], s['P0'])
        print(key, 'ht', s['fire_ht'][0]['t_end'], flush=True)
        json.dump(out, open(path, 'w'), separators=(',', ':'))
    fire.HEAT = 'en'


if __name__ == '__main__':
    if sys.argv[1:2] == ['--ht']:          # python run_designs.py --ht [key ...]
        ht_runs(sys.argv[2:]); sys.exit()
    fire.HEAT = 'en'
    keys = sys.argv[1:] or [k for k in designs.VARIANTS if os.path.exists(f'out/design_{k}.json')]
    path = 'out/designs.json'
    out = json.load(open(path)) if os.path.exists(path) else {}
    for key in keys:
        r = load_design(key)
        amb = ambient.analyse(key)
        json.dump(amb, open(f'out/ambient_{key}.json', 'w'), separators=(',', ':'))
        s = summary(key, r, amb)
        braced = model.BUILD[key]['sys'] == 'braced'
        s['fire'] = fire_runs(key, s['P0'], s['Kc3'], braced)
        print(key, 'C3', s['C3']['ratio'], 'K', s['Kc3'], 'P0', s['P0'],
              [(x['spring'], x['t_end'], round(x['Fmax'])) for x in s['fire']], flush=True)
        out[key] = s
        json.dump(out, open(path, 'w'), separators=(',', ':'))
    out['steel_T'] = fire.steel_T_hist()
    json.dump(out, open(path, 'w'), separators=(',', ':'))
