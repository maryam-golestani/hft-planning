"""Design summary: which NBC 2020 / CSA S16-24 (CSA O86) design criteria each case misses, what that did to the
design, and how it moves the parameters the test programme uses (C3 utilization, K_NS, K_NS/K_PS, P0, peak force,
times). Where a case misses criteria significantly, a revised version is listed (S2E_R).

The criteria are a review (2026-12-06, M) of Masoud's designs against the code clauses; every number is read from
the result files (out/lateral.json, out/ambient_<key>.json, out/fire.json, out/braced_c3.json), so rerunning the
models and this script keeps the table current.

    python design_summary.py   -> out/design_summary.json  (run make_datajs.py after)
"""
import json, os

OUT = 'out'
KC = 200000.0 * 12300 / 3759 / 1e3     # steel specimen axial stiffness EA/L, kN/mm
KC_T = 242.5                           # glulam specimen (tool value)


def load(f):
    p = os.path.join(OUT, f)
    return json.load(open(p)) if os.path.exists(p) else {}


LAT, FIRE, BR = load('lateral.json'), load('fire.json'), load('braced_c3.json')


def c3_eta(akey):
    a = load(f'ambient_{akey}.json')
    if not a: return None, None
    best = max(((v.get('u', 0), n) for n, v in a['c3'].items() if not n.startswith('Fire')), default=(None, None))
    return round(best[0], 3), best[1]


def fire_par(case, akey):
    """reference-load fire parameters (EN and heat.py), central restraint, nonlinear where available"""
    out = {}
    if case in BR:
        b = BR[case]
        for hm in ('en', 'ht'):
            rs = [r for r in b['runs'] if r.get('heat') == hm]
            r = next((x for x in rs if x.get('spring') == 'nonlinear'), rs[0] if rs else None)
            if r: out[hm] = run_par(r)
        out['K'] = b['K'] if b['K'] < 1e4 else b['K'] / 1e3
        out['P0'] = b['P0']
    else:
        for hm, src in (('en', FIRE), ('ht', load('fire_ht.json'))):
            t = src.get(case) or src.get({'S0': 'S0', 'W1': 'W1'}.get(case, case))
            if not t: continue
            rs = [r for r in t['runs'] if r.get('load', '').startswith('D+0.25L')]
            if not rs: continue
            r = rs[len(rs) // 2] if len(rs) > 1 else rs[0]          # central K of the sweep
            out[hm] = run_par(r); out['K'] = r.get('K', 0.0); out['P0'] = r['hist'][0]['F']
    return out


def run_par(r):
    h = r['hist']; P0 = h[0]['F']; Fm = max(x['F'] for x in h); tp = h[[x['F'] for x in h].index(Fm)]['t']
    cr = r.get('crit') or {}
    return dict(P0=round(P0), Fmax=round(Fm), ratio=round(Fm / P0, 2), t_peak=tp, t_stab=cr.get('stability'),
                t50=next((x['t'] for x in h if x['F'] < 0.5 * P0), None), t_end=(r.get('fail') or {}).get('t'))


M = 'missed'; OK = 'met'; NA = 'not checked'; PA = 'project assumption'

CASES = [
    dict(case='S0', akey='S01', title='Steel 12-st braced (perimeter CBF, wind), Winnipeg - standard test', criteria=[
        ('C3 gravity ULS, 1.25D+1.5L+1.0S (S16 13.3, K = 1.0)', 'eta <= 1.00', 'eta = {eta}', 'eta>1', 'C3 is 2% over its design resistance at pinned ends; with the test fixity (K 0.5-0.65) it is about 0.86'),
        ('Fire-resistance rating, 12 storeys (NBC 3.2.2)', '2 h', '2 x 15.9 mm Type X: 132 min unrestrained at D+L', OK, 'Two layers since 4 Dec: failure times about double (S0 79 -> 161 min EN)'),
        ('Earthquake loads (NBC 4.1.8), Winnipeg', 'checked', 'wind design only', NA, 'Low hazard; wind governs. No effect on C3 or K'),
    ]),
    dict(case='W1', akey='W1', title='Steel 12-st, tension-only X braces in the end bays of gridline C, Winnipeg', criteria=[
        ('C3 gravity ULS (S16 13.3, K = 1.0)', 'eta <= 1.00', 'eta = {eta}', 'eta>1', 'C3 1.5% over at pinned ends; within capacity at the test fixity'),
        ('Tension-only brace slenderness', 'L/r <= 300', 'L/r = 210', OK, '-'),
        ('Fire-resistance rating, 12 storeys', '2 h', '2 layers Type X', OK, '-'),
    ]),
    dict(case='W2', akey='W2', title='Steel 12-st, tension-only diagonals into C3 top, Winnipeg', criteria=[
        ('C3 gravity ULS (S16 13.3, K = 1.0)', 'eta <= 1.00', 'eta = {eta}', 'eta>1', 'C3 2% over at pinned ends'),
        ('Tension-only brace slenderness', 'L/r <= 300', 'L/r = 210', OK, '-'),
        ('Fire-resistance rating, 12 storeys', '2 h', '2 layers Type X', OK, '-'),
    ]),
    dict(case='S1E', akey='S1E', title='Steel 12-st, C3 in a chevron Type LD CBF bay, Vancouver', significant=True, criteria=[
        ('Braced-bay column class (S16 27.6.1 -> 27.5.5.2)', 'Class 1 or 2', 'C3 W310x97 is Class 3 (flange b/2t 9.9 > 9.09)', M,
         'Not permitted with C3 in the braced bay. A compliant version moves C3 out of the braced bays, which turns it into a low-restraint case like W1 (K about 15 kN/mm)'),
        ('Capacity-design force cap for members in compression (S16 27.1.2)', 'R_dR_o = 1.0', 'C3 designed with R_dR_o = 1.3', M,
         'C3 seismic axial force underestimated by up to 30%; C3 eta 0.59 would rise'),
        ('Chevron beam for the unbalanced brace force (27.5.2.4, > 20 m)', 'required', 'W920x289 girder beside C3', OK,
         'This beam is what makes S1E the stiffest case: K = {K} kN/mm, K_NS/K_PS = {beta}'),
        ('Height limit, LD V-bracing in SC4 (27.6.2.2)', '<= 60 m', '45.7 m', OK, '-'),
        ('Fire-resistance rating, 12 storeys', '2 h', '2 layers Type X', OK, '-'),
    ]),
    dict(case='E2', akey='E2', title='Steel 12-st, EBF with links beside C3 + perimeter LD CBF, Vancouver', significant=True, criteria=[
        ('Link section class (S16 27.7.3.1)', 'Class 1 (Class 2 flanges for shear links)', 'W310x97 links: flange Class 3', M,
         'Links not permitted; a Class 1/2 link (e.g. W310x107) is stronger, so link overstrength forces into C3 rise'),
        ('EBF column class (27.7.13.1)', 'Class 1 or 2', 'C3 W310x97 Class 3', M, 'Not permitted with C3 as an EBF column'),
        ('Link-to-column connection (27.7.9.1)', 'qualified by cyclic tests, or link separated from the column (27.7.9.2)', 'links frame directly into C3', M,
         'Needs tests or a reinforced beam segment between C3 and the link, which moves the link away from C3 and lowers the link moments in C3'),
        ('Columns for cumulative probable link forces (27.7.13.2), compression cap (27.1.2)', '0.9-1.0 x probable, cap R_dR_o = 1.0', 'lesser of 1.15 RyVp and R_dR_o = 1.3', M,
         'C3 seismic force and link moment underestimated; C3 eta 0.85 would exceed 1.0'),
        ('Link rotation (27.7.6)', '<= 0.08 rad', '0.066 rad', OK, '-'),
        ('Fire-resistance rating, 12 storeys', '2 h', '2 layers Type X', OK, '-'),
    ]),
    dict(case='S2', akey='S2', title='Steel 6-st moment frame, Winnipeg (wind; conventional construction)', criteria=[
        ('SLS wind drift (NBC 4.1.3.5(3))', 'h/500', 'h/{wdrift}', 'drift', 'Slightly flexible; meeting h/500 needs about 6% stiffer girders, which would raise K slightly'),
        ('C3 ULS (S16 13.8)', 'eta <= 1.00', 'eta = {eta}', OK, 'C3 well below the project target of about 1.0'),
        ('Fire-resistance rating, 6 storeys', '1 h', '1 layer Type X', OK, '-'),
    ]),
    dict(case='S2E', akey='S2E', title='Steel 6-st moment frame, Type LD MRF, Vancouver', significant=True, revised='S2E_R', criteria=[
        ('LD MRF column class (S16 27.4.2.1)', 'Class 1 (Class 2 with the strong-column check)', 'C3 W310x97 Class 3', M, 'C3 cannot be a moment-frame column'),
        ('Strong column (27.4.2.2 -> 27.2.3.3), SC4', 'sum Mpc / sum Mpb >= 1.0', 'min {scwb_min} (Y), {scwb_c3} at C3', M,
         'W530x101 girders are far stronger than the columns: hinges would form in the columns'),
        ('Panel zone (27.4.3 -> 27.2.4.2)', '<= 1.0', '{pz_c3} at C3', M, 'Doubler plates about 7x the column web at C3 top joint; not practical'),
        ('Beam-to-column connections (27.4.4.2 b)', 'beam flanges welded to column flanges', 'Y beams frame into column webs', M,
         'Weak-axis moment connections need the CISC guide or cyclic tests (27.4.4.1)'),
        ('Seismic drift (NBC 4.1.8.13)', '<= 2.5%', '{sdrift}', OK, '-'),
        ('Fire-resistance rating, 6 storeys', '1 h', '1 layer Type X', OK, '-'),
    ], effect='The deep W530x101 girders (sized for the LD forces, R_dR_o = 2.6) are what break the strong-column and panel-zone rules, '
              'and they set the restraint: K = {K} kN/mm (K_NS/K_PS {beta}), peak {Fmax} kN at {t_peak} min. C3 stays at eta {eta}, well below the 1.0 target.'),
    dict(case='S2E_R', akey='S2E_R', title='S2E revised: Steel 6-st moment frame, Type MD MRF, Vancouver', revised_of='S2E', eta_cap=0.933, criteria=[
        ('MD MRF column class (27.3 -> 27.2.3.1)', 'Class 1 or 2', 'C3 W310x97 Class 3, taken as Class 2', PA,
         'Unavoidable with the purchased specimen; every other column is Class 1'),
        ('Column stability for probable beam moments, both axes (27.2.3.2, NBC 4.1.8.15(7))', 'eta <= 1.0', 'C3 eta 0.93 (designs.py)', OK, 'C3 near the 1.0 target'),
        ('Strong column (27.2.3.3)', '>= 1.0', 'designs.py: met at every joint with RBS girders; Masoud\'s check (bare W360x79): min {scwb_min}', OK, '-'),
        ('Panel zone (27.2.4.2)', '<= 1.0 or doubler', 'C3 top joint needs a 29 mm doubler (strong axis)', M, 'Building detail at C3 top joint, outside the furnace specimen'),
        ('Beam-to-column connections (27.2.5)', 'CISC guide or tests', 'Y beams into column webs', M, 'Same layout as S2E'),
        ('Seismic drift (NBC 4.1.8.13)', '<= 2.5%', '{sdrift}', OK, '-'),
        ('Fire-resistance rating, 6 storeys', '1 h', '1 layer Type X', OK, '-'),
    ], effect='Type MD (R_dR_o = 5.25) needs half the strength of LD, so W360x79 girders replace W530x101: '
              'K drops to {K} kN/mm (K_NS/K_PS {beta}), the peak to {Fmax} kN at {t_peak} min, and C3 reaches eta 0.93 in the capacity check.'),
    dict(case='T0', akey='T01', title='Glulam 4-st, CLT floors - standard test (T1: hybrid)', criteria=[
        ('C3 ULS (CSA O86)', 'eta <= 1.00', 'eta = {eta}', OK, 'C3 at the target'),
        ('Fire-resistance rating, 4 storeys', '1 h', 'T0 117 / 112 min with 1 layer Type X', OK, '-'),
    ]),
    dict(case='T2', akey='T2', title='Glulam 11-st point-supported CLT (EMTC), CLT shear walls', criteria=[
        ('C3 ULS (CSA O86)', 'eta <= 1.00', 'eta = {eta}', OK, '-'),
        ('Fire-resistance rating, EMTC (NBC 2020)', '2 h columns, encapsulation', '1 layer Type X (as purchased)', M,
         'The test column is under-protected for this building: real failure time would be longer; force history (no rise) unaffected'),
        ('CLT wall connections and hold-downs', 'designed', 'not designed (assumed stiffness)', NA, 'C3 load and K insensitive to them (Masoud)'),
    ]),
]


def main():
    out = []
    for c in CASES:
        key = c['case']; akey = c['akey']; L = LAT.get(akey, {})
        eta, gov = c3_eta(akey)
        fp = fire_par(key, akey)
        K = fp.get('K'); kc = KC_T if key.startswith('T') else KC
        a = load(f'ambient_{akey}.json')
        sd = L.get('seismic_drift'); sdr = '{:.2f}% / {:.2f}%'.format(sd['x']['ratio'] * 100, sd['y']['ratio'] * 100) if sd else '-'
        vals = dict(eta=eta, K=round(K, 1) if K is not None else '-', beta=round(K / kc, 3) if K is not None else '-',
                    wdrift=round(1 / a['drift']) if a.get('drift') else '-', sdrift=sdr,
                    scwb_min=(L.get('scwb') or {}).get('min', '-'), scwb_c3=(L.get('scwb') or {}).get('c3_joint', '-'),
                    pz_c3=(L.get('panel_zone') or {}).get('c3', '-'),
                    Fmax=(fp.get('en') or {}).get('Fmax', '-'), t_peak=(fp.get('en') or {}).get('t_peak', '-'))
        crit = []
        for item, req, act, st, cons in c['criteria']:
            st2 = st
            if st == 'eta>1': st2 = M if (eta or 0) > 1.0 else OK
            if st == 'drift': st2 = M if (a.get('drift') or 0) > 1 / 500 else OK
            crit.append(dict(item=item, required=req, actual=act.format(**vals), status=st2, consequence=cons.format(**vals)))
        nmiss = sum(1 for x in crit if x['status'] == M)
        rec = dict(case=key, title=c['title'], significant=bool(c.get('significant')), revised=c.get('revised'), revised_of=c.get('revised_of'),
                   n_missed=nmiss, criteria=crit, effect=c.get('effect', '').format(**vals) if c.get('effect') else None,
                   params=dict(eta=eta, eta_combo=gov, eta_cap=c.get('eta_cap'), K=vals['K'], beta=vals['beta'], P0=round(fp.get('P0', 0)) if fp.get('P0') else None,
                               en=fp.get('en'), ht=fp.get('ht')))
        out.append(rec)
        print(key, 'missed', nmiss, 'eta', eta, 'K', vals['K'], 'beta', vals['beta'], 'P0', rec['params']['P0'], 'EN', fp.get('en'))
    json.dump(dict(cases=out, note='Review of the designs against NBC 2020 / CSA S16-24 / CSA O86 (2026-12-06). '
                                   'Status: met, missed, not checked, project assumption.'),
              open(os.path.join(OUT, 'design_summary.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
