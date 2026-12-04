"""Export the HFT planning results: data (CSV + JSON), figures (PNG), Word, PDF, LaTeX, a Jupyter notebook,
and one zip with everything.  Fire exposure is the ISO 834 standard fire in every case; what differs between
runs is the section thermal analysis (EN simplified code method, or 2D heat transfer with heat.py).
    python export.py            -> exports/<stamp>/... and exports/hfp-export-<stamp>.zip, exports/index.json
Needs matplotlib, python-docx and reportlab (installed automatically on first use).
"""
import csv, datetime, importlib, json, os, shutil, subprocess, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)


def need(mod, pkg):
    try:
        return importlib.import_module(mod)
    except ImportError:
        print(f'installing {pkg} ...', flush=True)
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--quiet', pkg])
        return importlib.import_module(mod)


need('matplotlib', 'matplotlib'); need('docx', 'python-docx'); need('reportlab', 'reportlab')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def load(f):
    p = os.path.join('out', f)
    if not os.path.exists(p):
        p = os.path.join('data', f)
    return json.load(open(p)) if os.path.exists(p) else None


EN, HT, BR = load('fire.json'), load('fire_ht.json'), load('braced_c3.json')
HC, AS = load('heat_compare.json'), load('aster_compare.json')
AMB = {k: load(f'ambient_{k}.json') for k in ('S01', 'S2', 'T01', 'T2', 'W1', 'W2', 'S1E', 'E2', 'S2E')}
LATD = load('lateral.json') or {}
if EN is None:
    sys.exit('no fire results yet: run the models first')

# M, 2026-12-04: 10 cases. S1, S1W, S1V and E1 dropped as duplicates; W1 is now the physical hybrid braced test.
ORIG = ['S0', 'S2', 'T0', 'T1', 'T2']   # cases with the K sweep in fire.json
CAND = [k for k in ('W1', 'W2', 'S1E', 'E2', 'S2E') if BR and k in BR]   # restraint from braced_c3 (nonlinear pushover)
PHYS = ['S0', 'W1', 'S2', 'T0', 'T1', 'T2']   # physical test matrix
DESC = {'S0': 'Steel 12-st braced, standard test',
        'W1': 'Steel 12-st braced, hybrid, tension-only X braces in the end bays (Winnipeg)',
        'W2': 'Steel 12-st braced, hybrid, tension-only diagonals into C3 (Winnipeg)',
        'S1E': 'Steel 12-st, hybrid, C3 in a seismic chevron CBF bay (Vancouver, Type LD)',
        'E2': 'Steel 12-st, hybrid, C3 beside EBF links (Vancouver, ductile)',
        'S2': 'Steel 6-st moment frame, hybrid (Winnipeg)',
        'S2E': 'Steel 6-st moment frame, seismic design (Vancouver)',
        'T0': 'Glulam 4-st, CLT floors, standard test', 'T1': 'Glulam 4-st, CLT floors, hybrid',
        'T2': 'Glulam 11-st point-supported CLT, hybrid (NBC 2020 EMTC: 2 h columns, normally 2 layers of Type X; the test keeps 1 layer)'}
ORDER = ['S0', 'W1', 'W2', 'S1E', 'E2', 'S2', 'S2E', 'T0', 'T1', 'T2']
OVDEF = [["Case / Scenario", "Short code used in files, and the descriptive name. \"physical\" = in the test matrix (S0, W1, S2, T0, T1, T2); \"numerical\" = modelled only."], ["Elevation through C3", "Frame on the gridline through C3: C3 in orange, braces red dashed (dotted = tension-only), EBF links thick orange."], ["C3 ambient factored load, 1.25D+1.5L (kN)", "Axial force in C3 (the ground-floor specimen column) under the ULS gravity combination 1.25D + 1.5L + 1.0S (dead, live and companion snow), with live-load reduction, from the ambient OpenSees model. This is the load C3 is designed for."], ["Fire load P₀ (kN)", "Axial force in C3 when the fire starts, under D + 0.25L + 0.25S (the reference fire load). The actuator holds this load at t = 0."], ["C3 η amb.", "Ambient utilization of C3: factored load / factored resistance (CSA S16 or O86), worst of all ULS combinations (gravity, wind, seismic). \"cap.\" = the same under capacity-design forces in the seismic cases. 1.0 = fully used."], ["η fire P₀/R", "Fire load ratio: P₀ divided by the column's ambient factored resistance R. It is the load level at the start of the fire test."], ["K_NS (kN/mm)", "Axial stiffness of the numerical substructure, i.e. the rest of the building, at the top of C3: the force needed to push C3's top up by 1 mm with C3 removed. In the hybrid test the actuator force follows F = P₀ + K_NS·u, where u is the upward movement of C3&#x27;s top. For the braced cases it is the initial slope of the nonlinear pushover."], ["K_NS/K_PS", "Stiffness ratio: K_NS of the numerical substructure divided by K_PS = EA/L of the physical specimen (W310×97: 654 kN/mm; glulam 297×298: 243 kN/mm). 0 is a standard test (free to expand); a larger ratio means the building holds the column back harder."], ["Peak force (kN)", "Highest C3 force during the hybrid run. The small text gives it as a multiple of P₀ and the time it occurs. Steel expands against the restraint, so its force rises above P₀; glulam hardly expands, so its peak stays at P₀."], ["F < 50% P₀ (min)", "Time at which the C3 force drops below half of P₀, i.e. the column has shed more than half its load to the building. \"—\" = it never drops that far."], ["End of run", "Time at which the column fails (the analysis stops converging because the column buckles, or the EN 1363-1 axial deformation criterion is reached), or \"> 180 min\" if it lasts the full 180 min ISO 834 fire."], ["C3 eta amb. (governing combination)", "The governing ULS combination for C3, i.e. the one that gives the highest utilization (the design envelope), is listed in the C3 axial loads table."]]
CNAME = {'1': 'Dead only', '2': 'Gravity (live)', '3': 'Gravity (snow)', '4': 'Wind', '5': 'Wind, min. dead', '6': 'Seismic'}
cname = lambda c: (CNAME[c[1]] + ': ' + c[3:]) if len(c) > 3 and c[0] == 'C' and c[1] in CNAME and c[2] == ' ' else c
TA = {'en': 'EN simplified (code method)', 'ht': '2D heat transfer (heat.py)'}


def central(F, t):
    rs = F[t]['runs']
    alt = next((r for r in rs if r.get('load') != rs[0].get('load')), None)
    K = alt['K'] if alt else rs[min(1, len(rs) - 1)]['K']
    return next(i for i, r in enumerate(rs) if r.get('load') == rs[0].get('load') and abs(r['K'] - K) < 1e-6)


def run_of(t, hm):
    if t in ORIG or t == 'S1':   # S1 kept only as the perimeter-bracing reference curve
        F = EN if hm == 'en' else HT
        if F is None: return None
        return F[t]['runs'][central(EN, t)]
    return next((r for r in BR[t]['runs'] if r['heat'] == hm and r['spring'] == 'nonlinear'), None)


def end(r):
    return r['fail']['t'] if r.get('fail') else None


CASES = [t for t in ORDER if t in ORIG or t in CAND]
stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M')
OUT = os.path.join('exports', stamp); FIG = os.path.join(OUT, 'figures'); DAT = os.path.join(OUT, 'data')
for d in (FIG, DAT): os.makedirs(d, exist_ok=True)

# ---------------- data ----------------
summary = []
for t in CASES:
    for hm in ('ht', 'en'):
        r = run_of(t, hm)
        if not r: continue
        P0 = r.get('P0') or (EN[t]['P0'] if t in ORIG else BR[t]['P0'])
        summary.append(dict(case=t, description=DESC[t], section_thermal_analysis=TA[hm], fire='ISO 834',
                            load=r.get('load', ''), K_kN_per_mm=round(r['K'], 3), P0_kN=round(P0), Fmax_kN=round(r['Fmax']),
                            t_peak_min=r['t_peak'], t50_min=r['t50'], end_min=end(r) or '>180',
                            end_reason=r['fail']['why'] if r.get('fail') else 'no failure by 180 min',
                            Fmin_kN=round(min(x['F'] for x in r['hist']))))
        with open(os.path.join(DAT, f'history_{t}_{hm}.csv'), 'w', newline='') as f:
            w = csv.writer(f); keys = [k for k in r['hist'][0].keys()]
            w.writerow([{'kt': 'K_PS_kN_per_mm', 'kns': 'K_NS_kN_per_mm'}.get(k, k) for k in keys] + ['K_NS_over_K_PS'])
            for x in r['hist']:
                kn = x.get('kns', r.get('K', 0.0)); kp = x.get('kt')
                w.writerow([x.get(k) for k in keys] + ['' if kp is None else ('inf' if kp <= 0 else round(kn / kp, 4))])
with open(os.path.join(DAT, 'summary.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(summary[0].keys())); w.writeheader(); w.writerows(summary)
if HC:
    with open(os.path.join(DAT, 'section_heating.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['quantity', 'method', 't_min', 'value'])
        for q, unit in (('steel', 'mean steel temperature C'), ('glulam', 'char depth mm')):
            for m, ser in HC[q].items():
                if isinstance(ser, list):
                    for a, b in ser: w.writerow([unit, m, a, b])
if BR:
    with open(os.path.join(DAT, 'restraint_curves.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['case', 'C3_top_disp_mm', 'added_force_kN'])
        for k in CAND:
            for a, b in BR[k]['curve']: w.writerow([k, a, b])
if AS:
    with open(os.path.join(DAT, 'opensees_vs_code_aster.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['building', 'K_opensees', 'K_aster', 'P_dead_opensees_kN', 'P_dead_aster_kN'])
        for k, v in AS.items(): w.writerow([k, round(v['K_os'], 3), round(v['K_aster'], 3), round(v['P_os'], 1), round(v['P_aster'], 1)])
json.dump(dict(summary=summary, fire_en=EN, fire_ht=HT, braced=BR, heat_compare=HC, aster_compare=AS),
          open(os.path.join(DAT, 'all_results.json'), 'w'), separators=(',', ':'))

# ---------------- figures ----------------
C_EN, C_HT, C_AS = '#2a3ad6', '#2a9d6a', '#e08a1e'
PCOL = {'S0': '#7c8bdc', 'S1': 'k', 'S2': '#2a9d6a', 'S1W': '#9b6bd6', 'S1E': '#c0262d', 'S1V': '#e08a1e', 'W1': '#4bb38a', 'W2': '#1d8fb8', 'E1': '#8a3ffc', 'E2': '#b5179e', 'S2E': '#d9a400', 'T0': '#7c8bdc', 'T1': 'k', 'T2': '#2a9d6a'}
plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.alpha': 0.3})
figs = []


def save(fig, name, cap):
    p = os.path.join(FIG, name); fig.tight_layout(); fig.savefig(p, dpi=200); plt.close(fig); figs.append((name, cap))


n = len(CASES); cols = 3; rows = (n + cols - 1) // cols
fig, axs = plt.subplots(rows, cols, figsize=(10, 2.6 * rows), squeeze=False)
for i, t in enumerate(CASES):
    ax = axs[i // cols][i % cols]
    for hm, c in (('en', C_EN), ('ht', C_HT)):
        r = run_of(t, hm)
        if r: ax.plot([x['t'] for x in r['hist']], [x['F'] for x in r['hist']], color=c, lw=1.6, label=TA[hm])
    re_ = run_of(t, 'en'); P0 = re_.get('P0') or EN.get(t, {}).get('P0')
    ax.axhline(P0 / 2, color='0.6', lw=0.8, ls='--')
    rh_ = run_of(t, 'ht') or re_
    nb = [(x['t'], min(x['Nb'], 4000)) for x in rh_['hist'] if x.get('Nb') is not None]
    if nb: ax.plot([a for a, b in nb], [b for a, b in nb], color='#8a1c1c', lw=1.2, ls='-.', label='N_b,fi(t), 2D HT')
    ax.set_ylim(0, max(max(x['F'] for x in rh_['hist']) * 1.25, P0 * 1.3))
    ax.set_title(t, fontsize=10, loc='left'); ax.set_xlim(0, 180); ax.set_xlabel('time (min)'); ax.set_ylabel('C3 force (kN)')
for j in range(n, rows * cols): axs[j // cols][j % cols].axis('off')
axs[0][0].legend(fontsize=8)
save(fig, 'fig_force_per_case.png', 'C3 axial force per case under the ISO 834 fire: EN simplified (code method) vs 2D heat transfer (heat.py), with the buckling resistance N_b,fi(t) (EN 1993-1-2 / EN 1995-1-2, dash-dot). Reference load D+0.25L+0.25S; braced cases (W1, W2, S1E, E2) and S2E with nonlinear restraint. Dashed: 50% of P0.')

# K_NS/K_PS during the hybrid tests (stability of the hybrid loop): K_PS = specimen axial tangent, K_NS = substructure tangent
HYB = [t for t in CASES if t not in ('S0', 'T0')]
def kratio(r):
    return [(x['t'], (x.get('kns', r.get('K', 0.0)) / x['kt']) if x['kt'] > 0 else float('inf'), x.get('kns', r.get('K', 0.0)), x['kt']) for x in r['hist'] if x.get('kt') is not None]
cols_ = 3; rows_ = (len(HYB) + cols_ - 1) // cols_
fig, axs = plt.subplots(rows_, cols_, figsize=(10, 2.5 * rows_), squeeze=False)
KHEAD = ['Case', 'Section thermal analysis', 'K_NS at start (kN/mm)', 'K_PS at start (kN/mm)', 'K_NS/K_PS at start', 'ratio >= 0.5 (min)', 'ratio >= 1 (min)', 'K_PS <= 0, loss of stability (min)']
KROWS = []
for i, t in enumerate(HYB):
    ax = axs[i // cols_][i % cols_]
    for hm, c in (('en', C_EN), ('ht', C_HT)):
        r = run_of(t, hm)
        if not r or r['hist'][0].get('kt') is None: continue
        k = kratio(r); ax.semilogy([a for a, b, *_ in k], [min(b, 100) for a, b, *_ in k], color=c, lw=1.5, label=TA[hm])
        ts = (r.get('crit') or {}).get('stability')
        if ts is not None: ax.axvline(ts, color=c, lw=0.9, ls=':')
        first = lambda v: next((a for a, b, *_ in k if b >= v), None)
        fk = lambda v: '—' if v is None else f'{v:g}'
        KROWS.append([t, TA[hm], f'{k[0][2]:.1f}', f'{k[0][3]:.0f}', f'{k[0][1]:.3f}', fk(first(0.5)), fk(first(1.0)), fk(ts)])
    ax.axhline(1, color='0.5', lw=0.8, ls='--'); ax.set_xlim(0, 180); ax.set_ylim(1e-3, 100)
    ax.set_title(t, fontsize=10, loc='left'); ax.set_xlabel('time (min)'); ax.set_ylabel('K_NS / K_PS')
for j in range(len(HYB), rows_ * cols_): axs[j // cols_][j % cols_].axis('off')
axs[0][0].legend(fontsize=7)
save(fig, 'fig_k_ratio.png', 'Stiffness ratio K_NS/K_PS during each hybrid test (log scale, clipped at 100): K_PS is the specimen axial tangent stiffness (model tangent condensed to the top of C3, minus the substructure), K_NS the substructure tangent (backbone slope for the nonlinear restraint). Dotted vertical lines: K_PS reaches zero (loss of stability), where the ratio goes to infinity. Dashed: ratio = 1.')
with open(os.path.join(DAT, 'k_ratio_summary.csv'), 'w', newline='') as f:
    w_ = csv.writer(f); w_.writerow(KHEAD); [w_.writerow(r) for r in KROWS]

fig, ax = plt.subplots(figsize=(8, 0.45 * len(CASES) + 1))
y = list(range(len(CASES)))[::-1]
for k, (hm, c, dy) in enumerate((('en', C_EN, 0.18), ('ht', C_HT, -0.18))):
    v = [(end(run_of(t, hm)) or 180) if run_of(t, hm) else 0 for t in CASES]
    ax.barh([yy + dy for yy in y], v, height=0.34, color=c, label=TA[hm])
ax.set_yticks(y); ax.set_yticklabels(CASES); ax.set_xlim(0, 185); ax.set_xlabel('end of run (min); 180 = no failure by 180 min'); ax.legend(fontsize=8, loc='lower right')
save(fig, 'fig_end_times.png', 'End of run per case and section thermal analysis (same ISO 834 fire).')

if HC:
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.4))
    for m, c, lab in (('en', C_EN, 'EN simplified (code method)'), ('ht', C_HT, '2D heat transfer – heat.py'), ('aster', C_AS, '2D heat transfer – Code_Aster')):
        for ax, q in ((a1, 'steel'), (a2, 'glulam')):
            ser = HC[q].get(m)
            if isinstance(ser, list) and ser:
                if m == 'aster': ax.plot([a for a, b in ser][::5], [b for a, b in ser][::5], 'o', ms=3.5, color=c, label=lab)
                else: ax.plot([a for a, b in ser], [b for a, b in ser], color=c, lw=1.6, label=lab)
    try:   # two layers (12-storey steel buildings)
        import fire as _f
        h2 = (load('heat.json') or {}).get('steel2')
        if h2: a1.plot([r['t'] for r in h2], [r['T'] for r in h2], '--', color=C_HT, lw=1.4, label='heat.py, 2 layers')
        e2 = _f.steel_temperature(180, d_p=31.8e-3, t_delay=24.0); a1.plot([r[0] for r in e2], [r[2] for r in e2], '--', color=C_EN, lw=1.4, label='EN, 2 layers')
    except Exception as ex:
        print('two-layer curves skipped:', ex)
    a1.set_ylabel('W310x97 mean temperature (°C)'); a2.set_ylabel('glulam char depth (mm)')
    for ax in (a1, a2): ax.set_xlabel('time (min), ISO 834 fire'); ax.set_xlim(0, 180)
    a1.legend(fontsize=8)
    save(fig, 'fig_section_thermal.png', 'Section thermal analysis under the ISO 834 fire: steel temperature behind one and two layers of 15.9 mm Type X board, and glulam char depth (board falls off at 40 min).')

if BR:
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.4))
    s1 = run_of('S1', 'ht') or run_of('S1', 'en')
    a1.plot([x['t'] for x in s1['hist']], [x['F'] for x in s1['hist']], color='k', lw=1.6, label='perimeter bracing only')
    K1 = AMB['S01']['Kc3'] if AMB['S01'] else 15.1
    a2.plot([-30, 30], [-30 * K1, 30 * K1], color='k', lw=1.4, label=f'perimeter bracing only (K = {K1:.1f} kN/mm)')
    for k in CAND:
        c = PCOL[k]
        r = run_of(k, 'ht') or run_of(k, 'en')
        a1.plot([x['t'] for x in r['hist']], [x['F'] for x in r['hist']], color=c, lw=1.6, label=k)
        cv = [p for p in BR[k]['curve'] if abs(p[0]) <= 30]
        a2.plot([p[0] for p in cv], [p[1] for p in cv], color=c, lw=1.6, label=k)
    a1.set_xlabel('time (min), ISO 834 fire'); a1.set_ylabel('C3 axial force (kN)'); a1.set_xlim(0, 180); a1.legend(fontsize=8)
    a2.set_xlabel('C3 top displacement (mm, + up)'); a2.set_ylabel('added force on C3 (kN)'); a2.legend(fontsize=8)
    save(fig, 'fig_braced_beside_C3.png', 'Bracing on gridline C (numerical cases): C3 force history (2D heat transfer) and the nonlinear restraint at C3 from a pushover of the building with C3 removed.')



# ---------------- 2D views: elevation along x through C3 (SAP2000-style diagrams) ----------------
import numpy as np


def memb(m, e, cn, n):
    cf = m['cf'][cn]; ll = e.get('llr', 1.0); A = np.array(m['nodes'][e['a']]); B = np.array(m['nodes'][e['b']]); L = np.linalg.norm(B - A); t = (B - A) / L
    if 'f' not in e: return None
    if not isinstance(e['f']['D'], list):
        N = sum(fc * e['f'].get(c, 0) * (ll if c == 'L' else 1) for c, fc in cf.items())
        if e.get('t'): N = max(0.0, 2 * N)   # tension-only pair (A/2 each): tension diagonal 2N, compression diagonal slack
        return L, (lambda x: (N, 0.0, 0.0)), True
    g = np.zeros(6)
    for c, fc in cf.items():
        if c in e['f']: g += fc * np.array(e['f'][c]) * (ll if c == 'L' else 1)
    w = sum(fc * e.get('w', {}).get(c, 0) * (ll if c == 'L' else 1) for c, fc in cf.items())
    Fi, Mi, q = g[:3], g[3:], np.array([0, 0, -w]); tF = np.cross(t, Fi) @ n; tq = np.cross(t, q) @ n; Mn = Mi @ n; N = -Fi @ t
    return L, (lambda x: (N, -tF - x * tq, Mn - x * tF - x * x / 2 * tq)), False


BLD = [('S01', 'S0'), ('W1', 'W1'), ('W2', 'W2'), ('S1E', 'S1E'), ('E2', 'E2'), ('S2', 'S2'), ('S2E', 'S2E'), ('T01', 'T0 / T1'), ('T2', 'T2')]
for key, nm in BLD:
    m = AMB.get(key)
    if not m or 'cf' not in m: continue
    sp = next(e for e in m['elems'] if e['k'] == 'spec'); yc = m['nodes'][sp['a']][1]; n = np.array([0, 1, 0])
    els = [e for e in m['elems'] if abs(m['nodes'][e['a']][1] - yc) < 0.01 and abs(m['nodes'][e['b']][1] - yc) < 0.01]
    rows = []
    for e in els:
        for cn in m['combos']:
            r = memb(m, e, cn, n)
            if not r: continue
            L, at, tr = r; xs = np.linspace(0, L, 2 if tr else 11); v = np.array([at(x) for x in xs])
            rows.append([e['k'], e['s']] + [round(c, 3) for c in m['nodes'][e['a']] + m['nodes'][e['b']]] + [cname(cn), round(v[0, 0], 1), round(v[0, 2], 1), round(v[-1, 2], 1), round(v[np.argmax(abs(v[:, 2])), 2], 1), round(max(abs(v[:, 1])), 1)])
    with open(os.path.join(DAT, f'member_forces_{key}_elevation_x_C3.csv'), 'w', newline='') as fh:
        w_ = csv.writer(fh); w_.writerow(['kind', 'section', 'x1', 'y1', 'z1', 'x2', 'y2', 'z2', 'combination', 'N_kN', 'M_i_kNm', 'M_j_kNm', 'M_max_kNm', 'V_max_kN']); w_.writerows(rows)
    H = max(m['nodes'][e['b']][2] for e in els); Wd = max(max(m['nodes'][e['a']][0], m['nodes'][e['b']][0]) for e in els)
    fig, axs = plt.subplots(1, 2, figsize=(10, min(9, 2.2 + 0.55 * H / 3.8 * 1.0 + 1)))
    for ax, (cn, dg) in zip(axs, ((m['combos'][1], 'M'), ('Fire D+0.25L+0.25S', 'N'))):
        vals = []
        for e in els:
            r = memb(m, e, cn, n)
            if not r: continue
            L, at, tr = r
            if tr and dg == 'M': vals.append((e, None, None)); continue
            xs = np.linspace(0, L, 2 if tr else 11); vals.append((e, xs / L, np.array([at(x)[0 if dg == 'N' else 2] for x in xs])))
        vmax = max([abs(v).max() for _, _, v in vals if v is not None] + [1e-9]); amp = 0.3 * 3.0 / vmax
        for e, fr, v in vals:
            A = np.array(m['nodes'][e['a']])[[0, 2]]; B = np.array(m['nodes'][e['b']])[[0, 2]]
            ax.plot(*zip(A, B), color='#e08a1e' if e.get('lk') else '0.2', lw=2.4 if e.get('lk') else 1.6 if e['k'] == 'spec' else 0.9,
                    ls=':' if e.get('t') else '--' if e['k'] in ('brace', 'wall') else '-')
            if v is None: continue
            d = (B - A) / np.linalg.norm(B - A); p = np.array([d[1], -d[0]])
            if p[1] > 1e-6 or (abs(p[1]) < 1e-6 and p[0] < 0): p = -p      # beams: + drawn below, columns: + to the right
            sg = -1 if dg == 'N' else 1
            P = np.array([A + (B - A) * f_ + p * vv * amp * sg for f_, vv in zip(fr, v)])
            for i in range(len(v) - 1):
                c = (C_EN if (v[i] + v[i + 1]) >= 0 else '#c0262d') if dg == 'N' else ('#d9a400' if (v[i] + v[i + 1]) >= 0 else '#c0262d')
                B0 = A + (B - A) * fr[i]; B1 = A + (B - A) * fr[i + 1]
                ax.fill([B0[0], P[i][0], P[i + 1][0], B1[0]], [B0[1], P[i][1], P[i + 1][1], B1[1]], color=c, alpha=0.35, lw=0)
            k = int(np.argmax(abs(v)))
            if abs(v[k]) > 0.15 * vmax: ax.text(*P[k], f'{v[k]:.0f}', fontsize=5.5, ha='center', va='center')
        ax.plot(*m['nodes'][sp['b']][0:1], m['nodes'][sp['b']][2], 'o', color='#c0262d', ms=4); ax.text(m['nodes'][sp['b']][0] + 0.3, m['nodes'][sp['b']][2] + 0.3, 'C3', color='#c0262d', fontsize=7)
        gxs = sorted({round(m['nodes'][e2[q]][0], 3) for e2 in m['elems'] if e2['k'] in ('col', 'spec') for q in ('a', 'b')})
        for i, gxv in enumerate(gxs):
            ax.plot([gxv, gxv], [-0.3, H + 1.2], color='0.6', lw=0.5, ls='-.', zorder=0)
            ax.text(gxv, H + 2.0, str(i + 1), ha='center', va='center', fontsize=7, fontweight='bold', bbox=dict(boxstyle='circle,pad=0.3', fc='white', ec='0.2', lw=0.8))
        ax.set_aspect('equal'); ax.set_xlim(-1.5, Wd + 1.5); ax.set_ylim(-0.8, H + 3.2); ax.grid(False)
        ax.set_title(('Bending moment M (kNm, sagging +), ' if dg == 'M' else 'Axial force N (kN; blue tension, red compression), ') + cname(cn), fontsize=8, loc='left')
        ax.set_xlabel('x (m)'); ax.set_ylabel('z (m)')
    gys = sorted({round(m['nodes'][e2[q]][1], 3) for e2 in m['elems'] if e2['k'] in ('col', 'spec') for q in ('a', 'b')}); gl = 'ABCDEFGHJK'[gys.index(round(yc, 3))]
    save(fig, f'fig_2d_{key}.png', f'{nm}: elevation on gridline {gl} through C3 (along x, y = {yc:.1f} m). Left: bending moment under {cname(m["combos"][1])}; right: axial force under the reference fire load D+0.25L+0.25S. Member forces combined from unit load cases with live-load reduction. Labels: largest value in each member.')

# ---------------- cross-case comparisons (draft paper sections) ----------------
KC_S = 200000 * 12300 / 3759 / 1e3; KC_T = 10300 * 297 * 298 / 3759 / 1e3
AKEY = {'S0': 'S01', 'S1': 'S01', 'S2': 'S2', 'T0': 'T01', 'T1': 'T01', 'T2': 'T2', 'S1W': 'S1W', 'S1E': 'S1E', 'S1V': 'S1V', 'W1': 'W1', 'W2': 'W2', 'E1': 'E1', 'E2': 'E2', 'S2E': 'S2E'}
FRAME = {'S0': 'standard test (no restraint)', 'S1': 'braced frame, C3 away from bracing', 'S2': '6-storey moment frame',
         'S1W': 'chevron wind braces beside C3', 'S1E': 'chevron seismic braces beside C3', 'S1V': 'V braces into C3 top',
         'W1': 'tension-only X braces, end bays (wind)', 'W2': 'tension-only diagonals from C3 top (wind)',
         'E1': 'CBF diagonals from C3 top (seismic)', 'E2': 'EBF, links beside C3 (seismic)', 'S2E': '6-storey moment frame, Vancouver seismic design',
         'T0': 'standard test (no restraint)', 'T1': '4-storey glulam + CLT', 'T2': 'point-supported CLT, 11 storeys'}
PCOL = {'S0': '#7c8bdc', 'S1': 'k', 'S2': '#2a9d6a', 'S1W': '#9b6bd6', 'S1E': '#c0262d', 'S1V': '#e08a1e', 'W1': '#4bb38a', 'W2': '#1d8fb8', 'E1': '#8a3ffc', 'E2': '#b5179e', 'S2E': '#d9a400', 'T0': '#7c8bdc', 'T1': 'k', 'T2': '#2a9d6a'}
HM = 'ht' if HT else 'en'


def crow(t):
    r = run_of(t, HM); st = t[0] != 'T'; P0 = r.get('P0') or (EN[t]['P0'] if t in ORIG else BR[t]['P0'])
    a = AMB.get(AKEY[t]) or {}; c3 = a.get('c3', {})
    etaD = BR[t]['eta_ambient'] if t in CAND else c3.get('C2 1.25D+1.5L+1.0S', {}).get('u')
    etaF = c3.get('Fire D+0.25L+0.25S', {}).get('u') if t not in CAND else (BR[t].get('eta_fire') or P0 / 3135)
    e = end(r)
    return dict(t=t, r=r, K=r['K'] or 0, beta=(r['K'] or 0) / (KC_S if st else KC_T), P0=P0, etaD=etaD, etaF=etaF, peak=r['Fmax'] / P0,
                tpk=r['t_peak'], t50=r['t50'], end=e, endtxt=f'{e:g} min' if e else '> 180 min',
                Fmin=min(x['F'] for x in r['hist']), why=r['fail']['why'] if r.get('fail') else 'no failure')


SC = [t for t in ('S0', 'W1', 'W2', 'S1E', 'E2', 'S2', 'S2E') if t in ORIG or t in CAND]
TC = ['T0', 'T1', 'T2']
R = {t: crow(t) for t in SC + TC}
f2 = lambda v: '—' if v is None else f'{v:.2f}'
f3 = lambda v: '—' if v is None else f'{v:.3f}'
nv = lambda v: '—' if v is None else f'{v:g}'
CHEAD = ['Case', 'Scenario', 'K_NS (kN/mm)', 'K_NS/K_PS', 'P0 (kN)', 'eta design (1.25D+1.5L)', 'eta fire', 'Peak F/P0', 'at (min)', 'F<50% P0 (min)', 'End', 'Min F (kN)']
crows = lambda ts: [[t, DESC[t], f"{R[t]['K']:.1f}", f"{R[t]['beta']:.3f}", f"{R[t]['P0']:.0f}", f2(R[t]['etaD']), f2(R[t]['etaF']),
                     f2(R[t]['peak']), nv(R[t]['tpk']), nv(R[t]['t50']), R[t]['endtxt'], f"{R[t]['Fmin']:.0f}"] for t in ts]
LAB = TA[HM]
tc = lambda t: min(R[t]['t50'] or 999, R[t]['end'] or 999)
s0, s1, s2 = R['S0'], R['W1'], R['S2']; cand = [R[t] for t in CAND if t != 'W1']
j = lambda xs: ' / '.join(xs)
P2 = (f"With {LAB} section temperatures, the unrestrained W310x97 (S0) reaches the end of the run at {s0['endtxt']}. In the braced building with tension-only X braces in the end bays, "
      f"away from C3 (W1), C3 sees K_NS/K_PS = {s1['beta']:.3f}: restraint adds {(s1['peak'] - 1) * 100:.0f}% to the axial force and the column ends at {s1['endtxt']}, "
      f"so a constant-load test represents it well. In the moment frame (S2, K_NS/K_PS = {s2['beta']:.3f}, eta fire = {f2(s2['etaF'])}) the force rises to "
      f"{s2['peak']:.2f} P0 at {nv(s2['tpk'])} min before the column sheds load; it falls below 50% P0 at {nv(s2['t50'])} min and ends at {s2['endtxt']}.")
hic = [c for c in cand if c['beta'] > 0.1]; lo_ = [c for c in cand if c['beta'] <= 0.1]
if lo_:
    P2 += (f" With the bracing on C3's gridline but away from it ({', '.join(c['t'] for c in lo_)}; K_NS/K_PS = {j(f3(c['beta']) for c in lo_)}), "
           f"C3 behaves as in W1 and ends at {j(c['endtxt'] for c in lo_)}.")
if hic:
    P2 += (f" When the bracing connects to C3 ({', '.join(c['t'] for c in hic)}; K_NS/K_PS = {j(f2(c['beta']) for c in hic)}), C3 becomes part of a vertical truss: "
           f"the force peaks at {j(f2(c['peak']) for c in hic)} P0 at about {j(nv(c['tpk']) for c in hic)} min, when the column reaches its own buckling "
           f"resistance, and then sheds load to the braced frame, dropping below 50% P0 at {j(nv(c['t50']) for c in hic)} min "
           f"(minimum force {j(f'{c['Fmin']:.0f}' for c in hic)} kN). The bracing layout matters more than whether the braces were sized for wind or seismic loads.")
ok = [t for t in SC if tc(t) < 999]; lo = min(ok, key=tc); hi = max(ok, key=tc)
P2 += f" Taking the earlier of failure and the loss of half of P0, the same protected section under the same fire lasts from {tc(lo):g} min ({lo}) to {tc(hi):g} min ({hi}) depending on where it stands in the frame."
t0, t1, t2 = R['T0'], R['T1'], R['T2']
P3 = (f"With {LAB} section temperatures, the encapsulated glulam column under constant load (T0, eta fire = {f2(t0['etaF'])}) ends at {t0['endtxt']} ({t0['why']}). "
      f"Because glulam barely expands, the frame never pushes back: the hybrid force stays at P0 (peak {t1['peak']:.2f} P0) until the residual section can no "
      f"longer carry it. In the 4-storey building (T1, K_NS/K_PS = {t1['beta']:.3f}) the frame then takes over part of the load and the run ends at {t1['endtxt']}"
      + (f", {t1['end'] - t0['end']:g} min later than the standard test." if t1['end'] and t0['end'] else '.')
      + f" In the 11-storey point-supported CLT building (T2, K_NS/K_PS = {t2['beta']:.3f}, eta fire = {f2(t2['etaF'])}) the force falls below 50% P0 at {nv(t2['t50'])} min and the run ends at {t2['endtxt']}."
      " The reserve a standard test hides is set by K_NS/K_PS, not by any load increase, which is the opposite of steel.")
PAIRS = [('S0', 'T0', 'standard test, eta about 1.0'), ('W1', 'T1', 'hybrid, eta about 1.0'), ('S2', 'T2', 'hybrid, moment frame vs point-supported CLT')]
PHEAD = ['Pair', 'eta design S / T', 'eta fire S / T', 'K_NS/K_PS S / T', 'Peak F/P0 S / T', 'F<50% P0 (min)', 'End S / T']
PROWS = [[f'{a} / {b} ({n})', f"{f2(R[a]['etaD'])} / {f2(R[b]['etaD'])}", f"{f2(R[a]['etaF'])} / {f2(R[b]['etaF'])}", f"{R[a]['beta']:.3f} / {R[b]['beta']:.3f}",
          f"{R[a]['peak']:.2f} / {R[b]['peak']:.2f}", f"{nv(R[a]['t50'])} / {nv(R[b]['t50'])}", f"{R[a]['endtxt']} / {R[b]['endtxt']}"] for a, b, n in PAIRS]
g0 = (t0['end'] or 180) - (s0['end'] or 180); g1 = (t1['end'] or 180) - (s1['end'] or 180)
P4 = (f"The steel and glulam buildings were designed so that C3 has nearly the same ambient utilization ({'; '.join(f'{a}/{b}: {f2(R[a][chr(101)+'taD'])} / {f2(R[b]['etaD'])}' for a, b, _ in PAIRS)}). "
      f"At the reference fire load the steel column carries a larger share of its capacity (eta fire {f2(s0['etaF'])} vs {f2(t0['etaF'])}), partly because of the "
      "different load ratios and partly because S16 and O86 define resistance differently; the paper must state which eta is matched. Under the same ISO 834 fire "
      f"and the same 15.9 mm Type X protection, the two materials respond to restraint in opposite directions: the steel force rises to {s1['peak']:.2f} P0 (W1) and "
      f"{s2['peak']:.2f} P0 (S2) before shedding, while the glulam force never rises and only sheds as the section chars. In the standard test the glulam column "
      f"lasts {g0:g} min longer ({t0['endtxt']} vs {s0['endtxt']}); with hybrid restraint the gap {'widens' if g1 > g0 else 'narrows'} to {g1:g} min "
      f"({t1['endtxt']} vs {s1['endtxt']}). Equal standard ratings or equal utilization therefore do not imply equal behaviour in the building, and a hybrid test is "
      "the only one of the two that shows the difference.")
PAPERS = [('Paper 2: steel, standard vs hybrid, and what the frame does', CHEAD, crows(SC), P2, 'fig_paper2_steel.png'),
          ('Paper 3: glulam, standard vs hybrid', CHEAD, crows(TC), P3, 'fig_paper3_glulam.png'),
          ('Paper 4: steel vs glulam at equal design utilization', PHEAD, PROWS, P4, 'fig_paper4_pairs.png')]
# lateral design basis (lateral.py): one table for every building
LHEAD = ['Building', 'Site, system', 'T1 x / y (s)', 'Wind V x / y (kN)', 'Wind drift', 'Seismic V x / y (kN)', 'Seismic drift x / y', 'Braces on gridline C (st. 1-4)', 'Max eta braces / columns', 'C3 eta capacity design']
LROWS = []
for k in ('S01', 'W1', 'W2', 'S1E', 'E2', 'S2', 'S2E', 'T01', 'T2'):
    S = LATD.get(k)
    if not S: continue
    w = S.get('wind', {}); sz = S.get('seismic'); bz = S.get('braces', {}); bc = S.get('brace_check', {})
    bu = max([b.get('u', 0) for b in bz.values()] + [b.get('u', 0) for b in bc.values()] + [0])
    cap = (S.get('capacity') or {}).get('c3_design')
    LROWS.append([{'S01': 'S0/S1', 'T01': 'T0/T1'}.get(k, k), f"{S['site']}, {S.get('system', '')}", f"{S['T']['x']:.2f} / {S['T']['y']:.2f}",
                  f"{w['x']['V']:.0f} / {w['y']['V']:.0f} ({w['x']['proc']})" if w else '-',
                  f"h/{S['wind_drift']['ratio']}" if S.get('wind_drift') else (f"h/{1 / AMB[k]['drift']:.0f}" if AMB.get(k) else '-'),
                  f"{sz['x']['V']:.0f} / {sz['y']['V']:.0f} (RdRo {sz['x']['RdRo']})" if sz else ('not required' if S['site'] == 'Winnipeg' else '-'),
                  f"{S['seismic_drift']['x']['ratio'] * 100:.2f}% / {S['seismic_drift']['y']['ratio'] * 100:.2f}%" if S.get('seismic_drift') else '-',
                  (bz['c0']['sec'] + (' (T only)' if bz['c0'].get('ten') else '')) if 'c0' in bz else '-',
                  f"{bu:.2f} / {S['col_max']:.2f}" if S.get('col_max') is not None else '-', f"{cap['u']:.2f}" if cap else '-'])
with open(os.path.join(DAT, 'lateral_design.csv'), 'w', newline='') as f:
    w_ = csv.writer(f); w_.writerow(LHEAD); w_.writerows(LROWS)
V_ = LATD.get('E2') or LATD.get('S1E') or {}
hz = V_.get('hazard', {})
PL = ("All buildings carry NBC 2020 wind loads in both directions (q1/50 = 0.45 kPa, dynamic procedure where fn < 1 Hz, Case A in the member checks and Cases A, B "
      "(75 % with 15 % eccentricity) and C (75 % in X and Y) in the brace and column design), with notional loads (0.005 x factored gravity) and P-delta (U2). "
      "The braced cases on gridline C were designed for them; the perimeter braces of the 12-storey building were only checked. "
      "T2 is 11 storeys (C3 eta about 0.96; 12 storeys gives 1.10 and 45.7 m, above the 42 m EMTC limit) with 7-ply CLT shear walls on all four sides (2 x 18 m + 2 x 16 m). "
      + (lambda w: f"Factored wind shear {w['v_kN_per_m']['x']} / {w['v_kN_per_m']['y']} kN/m of wall, chord {w['chord_comp_kN']} kN compression and {w['chord_tens_kN']} kN tension per 3 m strip; connections and hold-downs not designed." if w else '')(LATD.get('T2', {}).get('walls')) + " "
      + (f"The Vancouver cases (S1E, E2) also carry NBC 2020 seismic loads by the equivalent static force procedure, site class C hazard Sa(0.2) {hz['Sa']['0.2']}, "
         f"Sa(0.5) {hz['Sa']['0.5']}, Sa(1.0) {hz['Sa']['1.0']}, Sa(2.0) {hz['Sa']['2.0']} g ({hz['src']}), Mv = 1, IE = 1, accidental torsion 0.10 Dn, with the lowest RdRo of the systems in each "
         "direction (the perimeter chevrons are Type LD, so E2 also uses 2.6 in X). S1E is a Type LD CBF (chevrons) and E2 a ductile EBF with 1.0 m shear links beside C3; "
         "both were capacity-designed (brace probable resistances for S1E; 1.3 Ry Vp for E2's braces and beam outside the link), with column demands taken as "
         "the lesser of the capacity forces and an analysis with RdRo = 1.3. C3 storey 1 keeps the W310x97 specimen in every case." if hz else ''))
fig, ax = plt.subplots(figsize=(8, 3.2))
ks = [r[0] for r in LROWS]; xs = np.arange(len(ks))
wv = [LATD[k]['wind']['x']['V'] * 1.4 for k in ('S01', 'W1', 'W2', 'S1E', 'E2', 'S2', 'S2E', 'T01', 'T2') if k in LATD and LATD[k].get('wind')]
ev = [LATD[k]['seismic']['x']['V'] if LATD[k].get('seismic') else 0 for k in ('S01', 'W1', 'W2', 'S1E', 'E2', 'S2', 'S2E', 'T01', 'T2') if k in LATD and LATD[k].get('wind')]
ax.bar(xs - 0.2, wv, 0.4, color=C_EN, label='1.4 x wind, x'); ax.bar(xs + 0.2, ev, 0.4, color='#c0262d', label='seismic E, x')
ax.set_xticks(xs); ax.set_xticklabels(ks, fontsize=8); ax.set_ylabel('factored base shear (kN)'); ax.legend(fontsize=8)
save(fig, 'fig_lateral.png', 'Factored base shear in x per building: 1.4 x NBC 2020 wind (Winnipeg and Vancouver, q1/50 = 0.45 kPa) and NBC 2020 seismic E (Vancouver cases only).')
# overview: one row per case, with an elevation thumbnail figure
OORD = [t for t in ORDER if t in R]
OHEAD = ['Case', 'Scenario', 'Test', 'C3 ambient factored load, 1.25D+1.5L (kN)', 'Fire load P0 (kN)', 'C3 eta amb.', 'eta fire P0/R', 'K_NS (kN/mm)', 'K_NS/K_PS', 'Peak force (kN, F/P0, min)', 'F<50% P0 (min)', 'End of run']
OROWS = []
for t in OORD:
    x = R[t]; m = AMB.get(AKEY[t]) or {}; c3 = m.get('c3', {})
    uA = BR[t]['eta_ambient'] if t in CAND else max(v['u'] for n, v in c3.items() if n[0] == 'C')
    OROWS.append([t, DESC[t], 'physical' if t in PHYS else 'numerical', f"{c3['C2 1.25D+1.5L+1.0S']['P']:.0f}", f"{x['P0']:.0f}", f2(uA), f2(x['etaF']), f"{x['K']:.1f}", f3(x['beta']),
                  f"{x['r']['Fmax']:.0f} ({x['peak']:.2f}, {nv(x['tpk'])})", nv(x['t50']), x['endtxt']])
with open(os.path.join(DAT, 'overview.csv'), 'w', newline='') as f:
    w_ = csv.writer(f); w_.writerow(['section_thermal_analysis'] + OHEAD); [w_.writerow([LAB] + r) for r in OROWS]
nc = 7; nr = (len(OORD) + nc - 1) // nc
fig, axs = plt.subplots(nr, nc, figsize=(11, 2.6 * nr))
for ax in axs.flat: ax.axis('off')
for ax, t in zip(axs.flat, OORD):
    m = AMB.get(AKEY[t]); sp = next(e for e in m['elems'] if e['k'] == 'spec'); yc = m['nodes'][sp['a']][1]
    for e in m['elems']:
        if e['k'] == 'infill': continue
        A_, B_ = m['nodes'][e['a']], m['nodes'][e['b']]
        if abs(A_[1] - yc) > 0.01 or abs(B_[1] - yc) > 0.01: continue
        br = e['k'] in ('brace', 'wall')
        ax.plot([A_[0], B_[0]], [A_[2], B_[2]], color='#e05a00' if e['k'] == 'spec' else '#e08a1e' if e.get('lk') else '#c0262d' if br else '0.25',
                lw=2.4 if e['k'] == 'spec' or e.get('lk') else 0.9 if br else 0.7, ls=':' if e.get('t') else '--' if br else '-')
    ax.set_aspect('equal'); ax.set_title(f"{t}: K_NS/K_PS {R[t]['beta']:.2f}", fontsize=8)
save(fig, 'fig_overview.png', 'Elevations on the gridline through C3 for every case (C3 orange, braces red dashed, dotted = tension-only, EBF links thick orange). S0 and T0 are standard tests (K = 0) of the same columns.')
POV = ("One row per scenario, all under the same ISO 834 standard fire; C3 has two layers of 15.9 mm Type X in the 12-storey steel buildings (S0, W1, W2, S1E, E2) and one layer in S2, S2E and the glulam cases. What the columns mean: "
       + ' '.join(f"{h.replace(chr(8320), '0')}: {d.replace(chr(8320), '0')}" for h, d in OVDEF[2:]))
PAPERS.insert(0, ('Overview of all cases', [h for i, h in enumerate(OHEAD) if i != 1], [[v for i, v in enumerate(r) if i != 1] for r in OROWS],
                   POV + ' Scenario names are listed under Cases; data/overview.csv has them in the table.', 'fig_overview.png'))
# C3 loads by combination: unit D, L (with LLR), S recovered from the stored gravity / fire combinations; Ts = peak - P0 of the hybrid run
def c3unit(c3):
    PD = c3['C1 1.4D']['P'] / 1.4; F1 = c3['Fire D+0.25L+0.25S']['P']; F2 = c3['Fire D+0.5L+0.25S']['P']
    PL = (F2 - F1) / 0.25; PS = (F1 - PD - 0.25 * PL) / 0.25
    return PD, PL, PS
LDHEAD = ['Case', 'Governing ULS combination for C3', 'P (kN)', 'M (kNm)', 'eta', 'Squash load A.Fy (A.fc)', 'Unfactored buckling resistance', 'Factored Cr / Pr', 'D', 'D+0.25L', 'D+0.5L', 'D+0.25S', 'Ts = peak - P0', 'D+Ts+0.25L', 'D+Ts+0.5L', 'D+Ts+0.25S']
LDROWS = []
for t in OORD:
    c3 = AMB[AKEY[t]]['c3']; uD, uL, uS = c3unit(c3); g = max((n for n in c3 if n[0] == 'C'), key=lambda n: c3[n]['u'])
    Ts = max(0.0, R[t]['r']['Fmax'] - R[t]['P0'])
    _c2 = c3['C2 1.25D+1.5L+1.0S']; _st = t[0] != 'T'
    LDROWS.append([t, cname(g), f"{c3[g]['P']:.0f}", f"{abs(c3[g]['M']):.1f}", f"{c3[g]['u']:.2f}", '4305' if _st else '2230', '3484' if _st else '1542', f"{_c2['P'] / _c2['u']:.0f}"] + [f'{v:.0f}' for v in (uD, uD + .25 * uL, uD + .5 * uL, uD + .25 * uS, Ts, uD + Ts + .25 * uL, uD + Ts + .5 * uL, uD + Ts + .25 * uS)])
with open(os.path.join(DAT, 'c3_loads_by_combination.csv'), 'w', newline='') as f:
    w_ = csv.writer(f); w_.writerow(['section_thermal_analysis'] + [h + (' (kN)' if i > 4 or i == 2 else '') for i, h in enumerate(LDHEAD)]); [w_.writerow([LAB] + r) for r in LDROWS]
PLD = ("C3 axial loads in kN. D, L and S are the C3 axial forces from the unit dead, live (with live-load reduction) and snow load cases of the ambient model. "
       "The governing ULS combination is the one that gives C3 its highest utilization (the design envelope); P, M and eta are C3's factored axial force, bending moment and utilization under it (S16 or O86 interaction). C3 capacities: squash load A.Fy = 4305 kN (W310x97, 350 MPa) or A.fc = 2230 kN (glulam 297x298, 25.2 MPa), the real section strength without buckling; unfactored ambient buckling resistance Cr/0.9 = 3484 kN (CSA S16, KL = storey height 3.81 m) or Pr/0.8 = 1542 kN (CSA O86, K_D = 1); factored design resistance Cr = 3135 kN (phi 0.9) or Pr (phi 0.8, with K_D of the gravity case). Ts is the thermally induced axial force in C3: "
       f"the peak C3 force in the hybrid fire simulation (ISO 834, {LAB}, reference load D+0.25L+0.25S) minus P0, caused by restrained thermal expansion. "
       "It is taken from the run at the reference load and added unchanged to the other fire combinations, which is an estimate because Ts changes slightly "
       "with the load level. Ts is 0 for the standard tests (S0, T0) and for glulam, which hardly expands.")
PAPERS.insert(1, ('C3 axial loads by combination', LDHEAD, LDROWS, PLD, None))
# failure time by criterion (same run; runs continue past the EN 1363-1 limits to non-convergence or 180 min)
def fail_times(r, P0):
    h = r['hist']; c = r.get('crit') or {}; Fm = max(x['F'] for x in h); im = [x['F'] for x in h].index(Fm)
    back = 'no rise' if Fm < 1.01 * P0 else next((x['t'] for x in h[im:] if x['F'] <= P0), None)
    t50 = next((x['t'] for x in h if x['F'] < 0.5 * P0), None)
    vals = [v for v in (back, t50, c.get('contraction'), c.get('rate'), c.get('stability'), c.get('buckling')) if isinstance(v, (int, float))]
    return [back, t50, c.get('contraction'), c.get('rate'), c.get('stability'), c.get('buckling'), min(vals) if vals else None], c.get('nonconvergence')
FHEAD = ['Case', 'Force back to P0 after the peak (main)', 'F < 50% P0', 'EN 1363-1 contraction > h/100', 'EN 1363-1 rate > 3h/1000 per min',
         'Loss of stability (k_t <= 0 or non-convergence)', 'Buckling: F >= N_b,fi', 'Earliest']
fv = lambda v: '—' if v is None else (f'{v:g}' if isinstance(v, (int, float)) else v)
FROWS = []
for t in OORD:
    q, nc = fail_times(R[t]['r'], R[t]['P0'])
    FROWS.append([t] + [fv(v) for v in q[:4]] + [fv(q[4]) + (f' (n.c. {nc:g})' if nc is not None and nc != q[4] else '')] + [fv(v) for v in q[5:]])
with open(os.path.join(DAT, 'failure_criteria.csv'), 'w', newline='') as f:
    w_ = csv.writer(f); w_.writerow(['section_thermal_analysis'] + [h + (' (min)' if i else '') for i, h in enumerate(FHEAD)]); [w_.writerow([LAB] + r) for r in FROWS]
PF_ = ("Failure time in minutes by criterion, all on the same run (reference load D+0.25L+0.25S, " + LAB + "). The runs continue past the EN 1363-1 limits until the "
       "analysis stops converging or 180 min. Force back to P0: the time at which the C3 force, after rising with restrained expansion, falls back to P0 "
       "(Rodrigues, Neves); it applies only when the force rises ('no rise' for the standard tests and glulam). EN 1363-1: axial contraction from the start of "
       "heating > h/100 = 37.6 mm, or contraction rate > 3h/1000 = 11.3 mm/min. Loss of stability: the specimen's own axial tangent stiffness k_t (model tangent "
       "condensed to the top of C3, minus the substructure) reaches zero, or non-convergence (n.c.). Buckling: the C3 force reaches the buckling resistance "
       "N_b,fi(t) from EN 1993-1-2 4.2.3.2 (weak axis, buckling length 0.5h, gamma_M,fi = 1) or the EN 1995-1-2 reduced cross-section with k_c for glulam. "
       "'—' = not reached within the run.")
PAPERS.insert(2, ('Failure time by criterion', FHEAD, FROWS, PF_, None))
# 1 h FRR check (frr_1h.py): standard test conditions, unrestrained, D+L and the S101 App. C test load
try:
    FRR = load('frr_1h.json')
except Exception:
    FRR = None
if FRR:
    RHEAD = ['Column', 'Load', 'P (kN)', 'P / factored resistance', 'Failure (min)', '1 h?', '2 h?']
    RROWS = []
    for c, nm_ in (('S0', 'S0, W310x97'), ('T0', 'T0, glulam 297x298')):
        v = FRR.get(c)
        for x in (v['runs'] if v else []):
            if x['heat'] != HM:
                continue
            lab_ = x['load'].replace('S101 App. C test load Pr/alpha', f"CAN/ULC-S101 App. C test load Pr/alpha (alpha = {v['alpha']:.3f})").replace(' (reference)', ' (reference fire load)')
            RROWS.append([nm_ + (f", {x.get('layers', 1)} layer" + ('s' if x.get('layers', 1) > 1 else '') if c == 'S0' else ''), lab_, f"{x['P']:.0f}", f"{x['ratio']:.2f}", fv(x['end']) if x['end'] is not None else '> 180', 'yes' if (x['end'] or 999) >= 60 else 'no', 'yes' if (x['end'] or 999) >= 120 else 'no'])
    with open(os.path.join(DAT, 'frr_1h_check.csv'), 'w', newline='') as f:
        w_ = csv.writer(f); w_.writerow(['section_thermal_analysis'] + RHEAD); [w_.writerow([LAB] + r) for r in RROWS]
    PR_ = ("Standard furnace test conditions: ISO 834 / CAN/ULC-S101 fire, constant load, column free to expand (K_NS = 0), one layer of 15.9 mm Type X gypsum, "
           f"same column models as S0 and T0, {LAB}. Loads: D+L, the CAN/ULC-S101 Appendix C test load Pr/alpha with alpha = (1.25r + 1.5)/(r + 1), r = D/L, and the "
           "reference fire load. Failure is the earliest criterion (all runs end in loss of stability; the EN 1363-1 limits are not reached). "
           "Published support: (1) W310x97: NBC Appendix D Table D-2.6.1.F gives 1 h for 15.9 mm Type X gypsum when M/D >= 55 kg/m2 (M/D per D-2.6.4, heated "
           "perimeter 2(B+H); board fixed per D-2.6.5). C3 has M/D = 97/(2 x (0.305 + 0.308)) = 79, so 1 h is supported, independent of load. "
           "With two layers (31.8 mm, the 12-storey steel design) the same table needs M/D >= 75 for 2 h, so 2 h is supported, just. "
           "(2) Glulam 297x298: NBC Appendix D D-2.11.2(1)(c), columns on 4 sides, FRR = 0.1 f B (3 - B/D) = 59.5 f min; at full factored load (f = 1.0) the bare "
           "column is just under 60 min, and f rises above 1.0 for a partly loaded column (D+L is 0.71 of Pr; Figure D-2.11.2-A values not checked). D-2.11 gives no "
           "credit for gypsum. (3) CSA O86 Annex B as taught from the CWC Wood Design Manual (glulam char rate 0.70 mm/min, zero-strength layer 7 mm, K_fi = 1.35, "
           "phi = 1.0) credits 30 min to one 15.9 mm Type X layer in its worked examples, so the glulam only needs 30 min of charring resistance, which it clearly has. "
           "ULC/UL listed column designs were not checked. Sources: BC Building Code 2012 Appendix D (same text as NBC 2010); Ontario SB-2 (2024); CWC Chapter 10 "
           "Design for Fire Safety (based on WDM 2017, CSA O86-14, NBC 2015).")
    PAPERS.insert(3, ('1 h and 2 h FRR check: standard test conditions, unrestrained', RHEAD, RROWS, PR_, None))
# design assumptions (assumptions.py -> assumptions.json)
try:
    ASM = load('assumptions.json')
except Exception:
    ASM = None
if ASM:
    plain = lambda x: str(x).replace('_', '').replace('×', 'x').replace('η', 'eta').replace('Δ', 'delta').replace('θ', 'theta').replace('φ', 'phi').replace('α', 'alpha').replace('β', 'beta').replace('±', '+/-').replace('≤', '<=').replace('≥', '>=').replace('√', 'sqrt').replace('–', '-').replace('−', '-').replace('²', '2')
    hi = {h: i for i, h in enumerate(ASM['head'])}
    A1 = ['Case', 'Test', 'Location and code', 'Storeys, height, grid', 'Lateral system', 'Dead floor / roof (kPa)', 'Live, LLR at C3', 'Wind V x / y (kN)', 'Earthquake', 'C3 governing combination, η', 'K_NS (kN/mm)']
    A2 = ['Case', 'Floor system', 'Columns', 'Braces / walls', 'C3 fire protection']
    with open(os.path.join(DAT, 'design_assumptions.csv'), 'w', newline='') as f:
        w_ = csv.writer(f); w_.writerow([plain(h) for h in ASM['head']]); [w_.writerow([plain(v) for v in r]) for r in ASM['rows']]
    ATXT = ' '.join(f"{plain(t)}. " + ' '.join(f"{plain(a)}: {plain(b)}" for a, b in it) for t, it in ASM['sections'])
    PAPERS.insert(4, ('Design assumptions: all cases', [plain(h) for h in A1], [[plain(r[hi[h]]) for h in A1] for r in ASM['rows']],
                      'Common to all cases (snow 1.72 kPa Winnipeg roof, office live 2.4 kPa) and per-case values from the model files. ' + ATXT, None))
    PAPERS.insert(5, ('Design assumptions: member sections', A2, [[plain(r[hi[h]]) for h in A2] for r in ASM['rows']],
                      'Sections per case as modelled. Column groups upsized in the lateral design are listed in the lateral design table.', None))
PAPERS.insert(3, ('Hybrid stability: K_NS/K_PS during the test', KHEAD, KROWS,
                  "K_PS is the specimen's current axial tangent stiffness (the model tangent condensed to the top of C3, minus the substructure) and K_NS the "
                  "substructure tangent (constant for a linear spring, the pushover backbone slope for the nonlinear braced and S2E cases). The ratio grows as the "
                  "column heats and becomes infinite when K_PS reaches zero (loss of stability); it is the quantity to check against the stability limit of the "
                  "hybrid control loop. Reference load D+0.25L+0.25S, same runs as the failure table. Full time histories in data/history_<case>_<analysis>.csv "
                  "(columns K_PS_kN_per_mm, K_NS_kN_per_mm, K_NS_over_K_PS).", 'fig_k_ratio.png'))
PAPERS.append(('Lateral design basis (NBC 2020 wind and seismic)', LHEAD, LROWS, PL, 'fig_lateral.png'))
with open(os.path.join(DAT, 'cross_case_comparison.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['section_thermal_analysis'] + CHEAD)
    for r in crows(SC + TC): w.writerow([LAB] + r)
nh = lambda t: ([x['t'] for x in R[t]['r']['hist']], [x['F'] / R[t]['P0'] for x in R[t]['r']['hist']])
fig, (a1, ak, a2) = plt.subplots(1, 3, figsize=(14, 3.6))
for t in SC:
    ak.plot([x['t'] for x in R[t]['r']['hist']], [x['F'] for x in R[t]['r']['hist']], color=PCOL[t], lw=1.6, label=t)
    ak.axhline(R[t]['P0'] / 2, color=PCOL[t], lw=0.6, ls='--')
_nb = max((R[t]['r'] for t in SC if R[t]['r']['hist'][0].get('Nb') is not None), key=lambda r: len(r['hist']), default=None)
if _nb: ak.plot([x['t'] for x in _nb['hist']], [x['Nb'] for x in _nb['hist']], color='#8a1c1c', lw=1.4, ls='-.', label='N_b,fi(t), unfactored')
ak.axhline(4305, color='0.35', lw=0.9, ls=(0, (8, 3)), label='A.Fy = 4305 kN (squash)'); ak.axhline(3484, color='0.35', lw=0.9, ls='--', label='C_r/phi = 3484 kN (unfactored)')
ak.axhline(3135, color='k', lw=0.9, ls=':', label='C_r = 3135 kN (factored)'); ak.legend(fontsize=7, loc='upper right')
ak.set_xlim(0, 180); ak.set_xlabel('time (min), ISO 834 fire'); ak.set_ylabel('C3 force (kN)')
for t in SC: a1.plot(*nh(t), color=PCOL[t], lw=1.6, label=t)
a1.axhline(0.5, color='0.6', lw=0.8, ls='--'); a1.set_xlim(0, 180); a1.set_xlabel('time (min), ISO 834 fire'); a1.set_ylabel('C3 force F/P0'); a1.legend(fontsize=8, ncol=2)
for t in SC:
    a2.plot(R[t]['beta'], tc(t) if tc(t) < 999 else 180, 'o', ms=8, color=PCOL[t]); a2.annotate(t, (R[t]['beta'], tc(t) if tc(t) < 999 else 180), xytext=(6, 4), textcoords='offset points', fontsize=8)
a2.set_ylim(0, 195); a2.set_xlabel('stiffness ratio K_NS/K_PS'); a2.set_ylabel('failure or F < 50% P0 (min)')
save(fig, 'fig_paper2_steel.png', f'Paper 2 draft: steel cases under the same ISO 834 fire ({LAB}). Left: C3 force normalised by P0. Middle: absolute C3 force in kN (dashed: 50% P0 of each case), with the unfactored buckling resistance at the current steel temperature N_b,fi(t) (EN 1993-1-2, fy 350 MPa, fixed-fixed 0.5h, no phi; the same for every steel case) and the ambient capacities: squash load A.Fy = 4305 kN, unfactored buckling resistance C_r/phi = 3484 kN (CSA S16, KL = storey height) and the factored design resistance C_r = 3135 kN (phi = 0.9). The force never exceeds N_b,fi(t): the highest ratio over all runs is about 0.96, and after the peak the force follows the fibre model own resistance, about 4 % below N_b,fi(t). Peaks above C_r are expected because C_r includes phi and is a design value, not the physical capacity. Right: stiffness ratio against the earlier of failure and the force dropping below 50% P0.')
fig, (a1, ak, a2) = plt.subplots(1, 3, figsize=(14, 3.4))
for t in TC: ak.plot([x['t'] for x in R[t]['r']['hist']], [x['F'] for x in R[t]['r']['hist']], color=PCOL[t], lw=1.6, label=t)
_nb = max((R[t]['r'] for t in TC), key=lambda r: len(r['hist']))
ak.plot([x['t'] for x in _nb['hist'] if x.get('Nb')], [x['Nb'] for x in _nb['hist'] if x.get('Nb')], color='#8a1c1c', lw=1.4, ls='-.', label='N_b,fi(t), charred section')
_pr = AMB['T01']['c3']['C2 1.25D+1.5L+1.0S']; _pr = _pr['P'] / _pr['u']
ak.axhline(2230, color='0.35', lw=0.9, ls=(0, (8, 3)), label='A.fc = 2230 kN'); ak.axhline(1542, color='0.35', lw=0.9, ls='--', label='P_r/phi = 1542 kN (unfactored)')
ak.axhline(_pr, color='k', lw=0.9, ls=':', label=f'P_r = {_pr:.0f} kN (factored)')
ak.set_ylim(0, 2400); ak.legend(fontsize=7)
ak.set_xlim(0, 180); ak.set_xlabel('time (min), ISO 834 fire'); ak.set_ylabel('C3 force (kN)')
for t in TC: a1.plot(*nh(t), color=PCOL[t], lw=1.6, label=t)
a1.axhline(0.5, color='0.6', lw=0.8, ls='--'); a1.set_xlim(0, 180); a1.set_ylim(0, 1.1); a1.set_xlabel('time (min), ISO 834 fire'); a1.set_ylabel('C3 force F/P0'); a1.legend(fontsize=8)
lg = max((R[t]['r'] for t in TC), key=lambda r: r['hist'][-1]['t'])
a2.plot([x['t'] for x in lg['hist']], [x.get('dc') for x in lg['hist']], color='#b5651d', lw=1.6); a2.axvline(40, color='0.6', lw=0.8, ls='--')
a2.set_xlim(0, 180); a2.set_xlabel('time (min)'); a2.set_ylabel('char depth (mm)')
save(fig, 'fig_paper3_glulam.png', f'Paper 3 draft: glulam cases under the same ISO 834 fire ({LAB}). Left: C3 force normalised by P0. Middle: absolute C3 force in kN, with the buckling resistance of the charred section N_b,fi(t) (EN 1995-1-2, no factors) and the ambient capacities A.fc = 2230 kN, P_r/phi = 1542 kN and the factored P_r. Right: char depth; dashed line: board fall-off assumed at 40 min.')
fig, axs2 = plt.subplots(2, 3, figsize=(11, 6.0))
axs = axs2[0]
for ax, (a, b, n) in zip(axs2[1], PAIRS):
    for t, c in ((a, C_EN), (b, '#b5651d')): ax.plot([x['t'] for x in R[t]['r']['hist']], [x['F'] for x in R[t]['r']['hist']], color=c, lw=1.6)
    ax.set_xlim(0, 180); ax.set_xlabel('time (min)')
axs2[1][0].set_ylabel('C3 force (kN)')
for ax, (a, b, n) in zip(axs, PAIRS):
    ax.plot(*nh(a), color=C_EN, lw=1.6, label='steel W310x97'); ax.plot(*nh(b), color='#b5651d', lw=1.6, label='glulam 297x298')
    ax.axhline(0.5, color='0.6', lw=0.8, ls='--'); ax.set_xlim(0, 180); ax.set_title(f'{a} vs {b}: {n}', fontsize=9, loc='left'); ax.set_xlabel('time (min)')
axs[0].set_ylabel('F/P0'); axs[0].legend(fontsize=8)
save(fig, 'fig_paper4_pairs.png', f'Paper 4 draft: steel and glulam C3 at matched design utilization, same ISO 834 fire, steel with two layers and glulam with one layer of 15.9 mm Type X ({LAB}). Top: force normalised by P0; bottom: absolute force in kN.')

# ---------------- text ----------------
TITLE = 'HFT planning: virtual hybrid fire tests of column C3'
INTRO = ('Fire exposure is the ISO 834 standard fire, four sides, in every case. The section thermal analysis is either '
         'the EN simplified code method (EN 1993-1-2 lumped steel temperature, EN 1995-1-2 char depth) or 2D heat transfer '
         '(heat.py, verified against Code_Aster). The default results use 2D heat transfer. The building is condensed to an '
         'axial restraint K at the C3 interface (linear, or nonlinear for the braced cases W1, W2, S1E, E2 and for S2E, from a pushover with braces that buckle and yield). '
         'Reference load D + 0.25L + 0.25S.')
HEAD = ['Case', 'Section thermal analysis', 'K_NS (kN/mm)', 'P0 (kN)', 'Peak (kN)', 'at (min)', '50% P0 (min)', 'End (min)']
ROWS = [[s['case'], s['section_thermal_analysis'], f"{s['K_kN_per_mm']:.1f}", str(s['P0_kN']), str(s['Fmax_kN']), str(s['t_peak_min']),
         str(s['t50_min'] or '—'), str(s['end_min'])] for s in summary]
CASE_LINES = [f"{t} ({'physical' if t in PHYS else 'numerical'}): {DESC[t]}" for t in CASES]

# Word
import docx
from docx.shared import Inches, Pt
d = docx.Document(); d.add_heading(TITLE, 0); d.add_paragraph(f'Exported {datetime.datetime.now():%Y-%m-%d %H:%M}. ' + INTRO)
d.add_heading('Cases', 1)
for l in CASE_LINES: d.add_paragraph(l, style='List Bullet')
d.add_heading('Summary', 1)
tb = d.add_table(rows=1, cols=len(HEAD)); tb.style = 'Light Grid Accent 1'
for i, h in enumerate(HEAD): tb.rows[0].cells[i].text = h
for r in ROWS:
    cs = tb.add_row().cells
    for i, v in enumerate(r): cs[i].text = v
for row in tb.rows:
    for c in row.cells:
        for p in c.paragraphs:
            for run in p.runs: run.font.size = Pt(8)
d.add_heading('Draft results: cross-case comparisons', 1)
d.add_paragraph('Model predictions grouped as Papers 2, 3 and 4 would present them. The paragraphs are drafts generated from the current numbers.')
PF = [p[4] for p in PAPERS]
for ttl, hd, rw, txt, fg in PAPERS:
    d.add_heading(ttl, 2)
    if fg: d.add_picture(os.path.join(FIG, fg), width=Inches(6.3)); d.add_paragraph(dict(figs)[fg]).italic = True
    tb = d.add_table(rows=1, cols=len(hd)); tb.style = 'Light Grid Accent 1'
    for i, h in enumerate(hd): tb.rows[0].cells[i].text = h
    for r in rw:
        cs = tb.add_row().cells
        for i, v in enumerate(r): cs[i].text = v
    for row in tb.rows:
        for c in row.cells:
            for p in c.paragraphs:
                for run in p.runs: run.font.size = Pt(7)
    p = d.add_paragraph(); p.add_run('Draft text. ').bold = True; p.add_run(txt)
d.add_heading('Figures', 1)
for name, cap in figs:
    if name in PF: continue
    d.add_picture(os.path.join(FIG, name), width=Inches(6.3)); d.add_paragraph(cap).italic = True
d.save(os.path.join(OUT, 'hft-planning-report.docx'))

# PDF
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether
from PIL import Image as PILImage
ss = getSampleStyleSheet(); story = [Paragraph(TITLE, ss['Title']), Paragraph(INTRO, ss['BodyText']), Spacer(1, 8), Paragraph('Cases', ss['Heading2'])]
story += [Paragraph('• ' + l, ss['BodyText']) for l in CASE_LINES]
story += [Paragraph('Summary', ss['Heading2'])]
t = Table([HEAD] + ROWS, repeatRows=1)
t.setStyle(TableStyle([('FONTSIZE', (0, 0), (-1, -1), 7), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e8eaf2')),
                       ('GRID', (0, 0), (-1, -1), 0.25, colors.grey), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE')]))
story += [t, PageBreak(), Paragraph('Draft results: cross-case comparisons', ss['Heading2'])]
def pimg(p):
    w, h = PILImage.open(p).size; W = 17 * cm; return Image(p, width=W, height=W * h / w)
for ttl, hd, rw, txt, fg in PAPERS:
    story += [KeepTogether([Paragraph(ttl, ss['Heading3'])] + ([pimg(os.path.join(FIG, fg)), Paragraph('<i>' + dict(figs)[fg] + '</i>', ss['BodyText'])] if fg else [])), Spacer(1, 4)]
    from reportlab.lib.styles import ParagraphStyle
    from xml.sax.saxutils import escape as _esc
    cs = ParagraphStyle('cell', fontSize=6, leading=7.2)
    _len = [max(12, min(60, max(len(str(r[i])) for r in [hd] + rw))) for i in range(len(hd))]
    _cw = [17 * cm * l / sum(_len) for l in _len]   # wrap cells; widths by content, total = text width
    tt = Table([[Paragraph(_esc(str(v)), cs) for v in r] for r in [hd] + rw], repeatRows=1, colWidths=_cw)
    tt.setStyle(TableStyle([('FONTSIZE', (0, 0), (-1, -1), 6), ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 2), ('RIGHTPADDING', (0, 0), (-1, -1), 2), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e8eaf2')), ('GRID', (0, 0), (-1, -1), 0.25, colors.grey)]))
    story += [tt, Spacer(1, 4), Paragraph('<b>Draft text.</b> ' + txt, ss['BodyText']), Spacer(1, 10)]
story += [PageBreak(), Paragraph('Figures', ss['Heading2'])]
for name, cap in figs:
    if name in PF: continue
    p = os.path.join(FIG, name); w, h = PILImage.open(p).size; W = 17 * cm
    story += [Image(p, width=W, height=W * h / w), Paragraph('<i>' + cap + '</i>', ss['BodyText']), Spacer(1, 10)]
SimpleDocTemplate(os.path.join(OUT, 'hft-planning-report.pdf'), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm).build(story)

# LaTeX
def tex(s): return s.replace('\\', '/').replace('&', '\\&').replace('%', '\\%').replace('_', '\\_').replace('#', '\\#').replace('—', '--').replace('–', '--').replace('°', '$^\\circ$')
L = [r'\documentclass[11pt]{article}', r'\usepackage[margin=2cm]{geometry}', r'\usepackage{graphicx,booktabs}', r'\usepackage[utf8]{inputenc}',
     r'\title{' + tex(TITLE) + '}', r'\date{' + datetime.date.today().isoformat() + '}', r'\begin{document}', r'\maketitle', tex(INTRO), '',
     r'\section*{Cases}', r'\begin{itemize}'] + [r'\item ' + tex(l) for l in CASE_LINES] + [r'\end{itemize}',
     r'\section*{Summary}', r'\begin{table}[h]\centering\scriptsize', r'\begin{tabular}{ll' + 'r' * (len(HEAD) - 2) + '}', r'\toprule',
     ' & '.join(tex(h) for h in HEAD) + r' \\', r'\midrule'] + [' & '.join(tex(v) for v in r) + r' \\' for r in ROWS] + [r'\bottomrule', r'\end{tabular}', r'\end{table}']
L += [r'\section*{Draft results: cross-case comparisons}']
for ttl, hd, rw, txt, fg in PAPERS:
    L += [r'\subsection*{' + tex(ttl) + '}'] + ([r'\begin{figure}[h]\centering', r'\includegraphics[width=\textwidth]{figures/' + fg + '}', r'\caption{' + tex(dict(figs)[fg]) + '}', r'\end{figure}'] if fg else []) + [
          r'\begin{table}[h]\centering\tiny', r'\begin{tabular}{l' + 'l' * (len(hd) - 1) + '}', r'\toprule', ' & '.join(tex(h) for h in hd) + r' \\', r'\midrule']
    L += [' & '.join(tex(v) for v in r) + r' \\' for r in rw] + [r'\bottomrule', r'\end{tabular}', r'\end{table}', r'\paragraph{Draft text.} ' + tex(txt), '']
for name, cap in figs:
    if name in PF: continue
    L += [r'\begin{figure}[h]\centering', r'\includegraphics[width=\textwidth]{figures/' + name + '}', r'\caption{' + tex(cap) + '}', r'\end{figure}']
L += [r'\end{document}']
open(os.path.join(OUT, 'hft-planning-report.tex'), 'w', encoding='utf-8').write('\n'.join(L))

# Jupyter notebook (reloads the CSVs and redraws the main figures)
def md(s): return dict(cell_type='markdown', metadata={}, source=s)
def code(s): return dict(cell_type='code', metadata={}, execution_count=None, outputs=[], source=s)
cells = [md(f'# {TITLE}\n\n{INTRO}\n\n' + '\n'.join('- ' + l for l in CASE_LINES)),
         code("import pandas as pd, matplotlib.pyplot as plt, glob, os\nS = pd.read_csv('data/summary.csv')\nS"),
         md('## C3 force history per case (same ISO 834 fire; two section thermal analyses)'),
         code("cases = list(dict.fromkeys(S['case']))\nfig, axs = plt.subplots((len(cases)+2)//3, 3, figsize=(12, 3*((len(cases)+2)//3)), squeeze=False)\n"
              "for ax, c in zip(axs.flat, cases):\n    for hm, col in (('en', 'tab:blue'), ('ht', 'tab:green')):\n"
              "        f = f'data/history_{c}_{hm}.csv'\n        if os.path.exists(f):\n            h = pd.read_csv(f); ax.plot(h.t, h.F, color=col, label=hm)\n"
              "    ax.set_title(c); ax.set_xlim(0, 180); ax.set_xlabel('time (min)'); ax.set_ylabel('C3 force (kN)')\naxs[0][0].legend(); plt.tight_layout()"),
         md('## Section thermal analysis'),
         code("if os.path.exists('data/section_heating.csv'):\n    H = pd.read_csv('data/section_heating.csv')\n    for q in H.quantity.unique():\n"
              "        plt.figure(figsize=(6, 3.5))\n        for m, g in H[H.quantity == q].groupby('method'): plt.plot(g.t_min, g.value, label=m)\n"
              "        plt.xlabel('time (min), ISO 834'); plt.ylabel(q); plt.legend(); plt.show()"),
         md('## Draft results: cross-case comparisons (Papers 2, 3, 4)\n\n' + '\n\n'.join(f'### {p[0]}\n\n**Draft text.** {p[3]}' for p in PAPERS)),
         code("C = pd.read_csv('data/cross_case_comparison.csv')\nC"),
         code("fig, ax = plt.subplots(1, 2, figsize=(12, 3.5))\nfor c in C.Case:\n    f = f'data/history_{c}_ht.csv' if os.path.exists(f'data/history_{c}_ht.csv') else f'data/history_{c}_en.csv'\n"
              "    h = pd.read_csv(f); P0 = float(C[C.Case == c]['P0 (kN)'].iloc[0])\n    ax[0 if c[0] == 'S' else 1].plot(h.t, h.F / P0, label=c)\n"
              "for a, ttl in zip(ax, ('steel', 'glulam')): a.axhline(0.5, ls='--', c='0.6'); a.set_xlim(0, 180); a.set_title(ttl); a.set_xlabel('time (min)'); a.set_ylabel('F/P0'); a.legend()"),
         md('## Restraint at C3, braced bays beside C3'),
         code("if os.path.exists('data/restraint_curves.csv'):\n    R = pd.read_csv('data/restraint_curves.csv')\n    for c, g in R.groupby('case'): plt.plot(g.C3_top_disp_mm, g.added_force_kN, label=c)\n"
              "    plt.xlim(-30, 30); plt.xlabel('C3 top displacement (mm)'); plt.ylabel('added force (kN)'); plt.legend(); plt.show()")]
json.dump(dict(cells=cells, metadata=dict(kernelspec=dict(name='python3', display_name='Python 3', language='python')), nbformat=4, nbformat_minor=5),
          open(os.path.join(OUT, 'hft-planning.ipynb'), 'w'), indent=1)
open(os.path.join(OUT, 'README.txt'), 'w').write(
    f'{TITLE}\nExported {stamp}.\n\n{INTRO}\n\nhft-planning-report.docx / .pdf / .tex  report (LaTeX: compile next to figures/)\n'
    'hft-planning.ipynb  notebook that reloads data/ and redraws the figures\ndata/  summary.csv, cross_case_comparison.csv, member_forces_<building>_elevation_x_C3.csv, per-run histories, section heating, restraint curves, all_results.json\nfigures/  PNG figures\n')

# zip
zp = os.path.join('exports', f'hfp-export-{stamp}.zip')
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for dp, _, fns in os.walk(OUT):
        for fn in fns:
            z.write(os.path.join(dp, fn), os.path.relpath(os.path.join(dp, fn), 'exports'))
files = {k: f'exports/{stamp}/{v}' for k, v in (('word', 'hft-planning-report.docx'), ('pdf', 'hft-planning-report.pdf'),
                                                ('latex', 'hft-planning-report.tex'), ('notebook', 'hft-planning.ipynb'),
                                                ('csv', 'data/summary.csv'), ('comparison_csv', 'data/cross_case_comparison.csv'), ('json', 'data/all_results.json'))}
files['zip'] = zp.replace(os.sep, '/')
json.dump(dict(stamp=stamp, files=files), open(os.path.join('exports', 'index.json'), 'w'), indent=1)
print('export written:', os.path.abspath(zp), flush=True)
