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
AMB = {k: load(f'ambient_{k}.json') for k in ('S01', 'S2', 'T01', 'T2', 'S1W', 'S1E', 'S1V')}
if EN is None:
    sys.exit('no fire results yet: run the models first')

ORIG = ['S0', 'S1', 'S2', 'T0', 'T1', 'T2']
CAND = [k for k in ('S1W', 'S1E', 'S1V') if BR and k in BR]
DESC = {'S0': 'braced steel, 12 storeys, standard test (K = 0)', 'S1': 'braced steel, 12 storeys, hybrid',
        'S2': 'steel moment frame, 6 storeys, hybrid', 'T0': 'glulam + CLT + topping, 4 storeys, standard test',
        'T1': 'glulam + CLT + topping, 4 storeys, hybrid', 'T2': 'point-supported CLT, 6 storeys, hybrid',
        'S1W': 'as S1 + chevron wind braces beside C3 (Winnipeg), numerical candidate',
        'S1E': 'as S1 + chevron seismic braces beside C3 (Vancouver), numerical candidate',
        'S1V': 'as S1 + V braces into C3 top (Winnipeg), numerical candidate'}
TA = {'en': 'EN simplified (code method)', 'ht': '2D heat transfer (heat.py)'}


def central(F, t):
    rs = F[t]['runs']
    alt = next((r for r in rs if r.get('load') != rs[0].get('load')), None)
    K = alt['K'] if alt else rs[min(1, len(rs) - 1)]['K']
    return next(i for i, r in enumerate(rs) if r.get('load') == rs[0].get('load') and abs(r['K'] - K) < 1e-6)


def run_of(t, hm):
    if t in ORIG:
        F = EN if hm == 'en' else HT
        if F is None: return None
        return F[t]['runs'][central(EN, t)]
    return next((r for r in BR[t]['runs'] if r['heat'] == hm and r['spring'] == 'nonlinear'), None)


def end(r):
    return r['fail']['t'] if r.get('fail') else None


CASES = ORIG[:2] + CAND + ORIG[2:]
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
            w = csv.writer(f); keys = [k for k in r['hist'][0].keys()]; w.writerow(keys)
            for x in r['hist']: w.writerow([x.get(k) for k in keys])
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
    ax.set_title(t, fontsize=10, loc='left'); ax.set_xlim(0, 180); ax.set_xlabel('time (min)'); ax.set_ylabel('C3 force (kN)')
for j in range(n, rows * cols): axs[j // cols][j % cols].axis('off')
axs[0][0].legend(fontsize=8)
save(fig, 'fig_force_per_case.png', 'C3 axial force per case under the ISO 834 fire: EN simplified (code method) vs 2D heat transfer (heat.py). Reference load D+0.25L+0.25S, central restraint; S1W/S1E/S1V with nonlinear restraint. Dashed: 50% of P0.')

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
    a1.set_ylabel('W310x97 mean temperature (°C)'); a2.set_ylabel('glulam char depth (mm)')
    for ax in (a1, a2): ax.set_xlabel('time (min), ISO 834 fire'); ax.set_xlim(0, 180)
    a1.legend(fontsize=8)
    save(fig, 'fig_section_thermal.png', 'Section thermal analysis under the ISO 834 fire: steel temperature behind one layer of 15.9 mm Type X board, and glulam char depth (board falls off at 40 min).')

if BR:
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.4))
    s1 = run_of('S1', 'ht') or run_of('S1', 'en')
    a1.plot([x['t'] for x in s1['hist']], [x['F'] for x in s1['hist']], color='k', lw=1.6, label='S1')
    K1 = AMB['S01']['Kc3'] if AMB['S01'] else 15.1
    a2.plot([-30, 30], [-30 * K1, 30 * K1], color='k', lw=1.4, label=f'S1 (K = {K1:.1f} kN/mm)')
    for k, c in zip(CAND, ('#7c8bdc', '#c0262d', C_AS)):
        r = run_of(k, 'ht') or run_of(k, 'en')
        a1.plot([x['t'] for x in r['hist']], [x['F'] for x in r['hist']], color=c, lw=1.6, label=k)
        cv = [p for p in BR[k]['curve'] if abs(p[0]) <= 30]
        a2.plot([p[0] for p in cv], [p[1] for p in cv], color=c, lw=1.6, label=k)
    a1.set_xlabel('time (min), ISO 834 fire'); a1.set_ylabel('C3 axial force (kN)'); a1.set_xlim(0, 180); a1.legend(fontsize=8)
    a2.set_xlabel('C3 top displacement (mm, + up)'); a2.set_ylabel('added force on C3 (kN)'); a2.legend(fontsize=8)
    save(fig, 'fig_braced_beside_C3.png', 'Braced bays beside C3 (numerical candidates): C3 force history (2D heat transfer) and the nonlinear restraint at C3 from a pushover of the building with C3 removed.')



# ---------------- 2D views: elevation along x through C3 (SAP2000-style diagrams) ----------------
import numpy as np


def memb(m, e, cn, n):
    cf = m['cf'][cn]; ll = e.get('llr', 1.0); A = np.array(m['nodes'][e['a']]); B = np.array(m['nodes'][e['b']]); L = np.linalg.norm(B - A); t = (B - A) / L
    if 'f' not in e: return None
    if not isinstance(e['f']['D'], list):
        N = sum(fc * e['f'].get(c, 0) * (ll if c == 'L' else 1) for c, fc in cf.items()); return L, (lambda x: (N, 0.0, 0.0)), True
    g = np.zeros(6)
    for c, fc in cf.items():
        if c in e['f']: g += fc * np.array(e['f'][c]) * (ll if c == 'L' else 1)
    w = sum(fc * e.get('w', {}).get(c, 0) * (ll if c == 'L' else 1) for c, fc in cf.items())
    Fi, Mi, q = g[:3], g[3:], np.array([0, 0, -w]); tF = np.cross(t, Fi) @ n; tq = np.cross(t, q) @ n; Mn = Mi @ n; N = -Fi @ t
    return L, (lambda x: (N, -tF - x * tq, Mn - x * tF - x * x / 2 * tq)), False


BLD = [('S01', 'S0 / S1'), ('S1W', 'S1W'), ('S1E', 'S1E'), ('S1V', 'S1V'), ('S2', 'S2'), ('T01', 'T0 / T1'), ('T2', 'T2')]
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
            rows.append([e['k'], e['s']] + [round(c, 3) for c in m['nodes'][e['a']] + m['nodes'][e['b']]] + [cn, round(v[0, 0], 1), round(v[0, 2], 1), round(v[-1, 2], 1), round(v[np.argmax(abs(v[:, 2])), 2], 1), round(max(abs(v[:, 1])), 1)])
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
            ax.plot(*zip(A, B), color='0.2', lw=1.6 if e['k'] == 'spec' else 0.9, ls='--' if e['k'] in ('brace', 'wall') else '-')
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
        ax.set_title(('Bending moment M (kNm, sagging +), ' if dg == 'M' else 'Axial force N (kN; blue tension, red compression), ') + cn, fontsize=8, loc='left')
        ax.set_xlabel('x (m)'); ax.set_ylabel('z (m)')
    gys = sorted({round(m['nodes'][e2[q]][1], 3) for e2 in m['elems'] if e2['k'] in ('col', 'spec') for q in ('a', 'b')}); gl = 'ABCDEFGHJK'[gys.index(round(yc, 3))]
    save(fig, f'fig_2d_{key}.png', f'{nm}: elevation on gridline {gl} through C3 (along x, y = {yc:.1f} m). Left: bending moment under {m["combos"][1]}; right: axial force under the reference fire load D+0.25L+0.25S. Member forces combined from unit load cases with live-load reduction. Labels: largest value in each member.')

# ---------------- cross-case comparisons (draft paper sections) ----------------
KC_S = 200000 * 12300 / 3759 / 1e3; KC_T = 10300 * 297 * 298 / 3759 / 1e3
AKEY = {'S0': 'S01', 'S1': 'S01', 'S2': 'S2', 'T0': 'T01', 'T1': 'T01', 'T2': 'T2', 'S1W': 'S1W', 'S1E': 'S1E', 'S1V': 'S1V'}
FRAME = {'S0': 'standard test (no restraint)', 'S1': 'braced frame, C3 away from bracing', 'S2': '6-storey moment frame',
         'S1W': 'chevron wind braces beside C3', 'S1E': 'chevron seismic braces beside C3', 'S1V': 'V braces into C3 top',
         'T0': 'standard test (no restraint)', 'T1': '4-storey glulam + CLT', 'T2': 'point-supported CLT, 6 storeys'}
PCOL = {'S0': '#7c8bdc', 'S1': 'k', 'S2': '#2a9d6a', 'S1W': '#9b6bd6', 'S1E': '#c0262d', 'S1V': '#e08a1e', 'T0': '#7c8bdc', 'T1': 'k', 'T2': '#2a9d6a'}
HM = 'ht' if HT else 'en'


def crow(t):
    r = run_of(t, HM); st = t[0] == 'S'; P0 = r.get('P0') or (EN[t]['P0'] if t in ORIG else BR[t]['P0'])
    a = AMB.get(AKEY[t]) or {}; c3 = a.get('c3', {})
    etaD = BR[t]['eta_ambient'] if t in CAND else c3.get('C2 1.25D+1.5L+1.0S', {}).get('u')
    etaF = c3.get('Fire D+0.25L+0.25S', {}).get('u') if t not in CAND else (BR[t].get('eta_fire') or P0 / 3135)
    e = end(r)
    return dict(t=t, r=r, K=r['K'] or 0, beta=(r['K'] or 0) / (KC_S if st else KC_T), P0=P0, etaD=etaD, etaF=etaF, peak=r['Fmax'] / P0,
                tpk=r['t_peak'], t50=r['t50'], end=e, endtxt=f'{e:g} min' if e else '> 180 min',
                Fmin=min(x['F'] for x in r['hist']), why=r['fail']['why'] if r.get('fail') else 'no failure')


SC = [t for t in ('S0', 'S1', 'S1W', 'S1E', 'S1V', 'S2') if t in ORIG or t in CAND]
TC = ['T0', 'T1', 'T2']
R = {t: crow(t) for t in SC + TC}
f2 = lambda v: '—' if v is None else f'{v:.2f}'
nv = lambda v: '—' if v is None else f'{v:g}'
CHEAD = ['Case', 'Frame', 'K (kN/mm)', 'beta', 'P0 (kN)', 'eta design', 'eta fire', 'Peak F/P0', 'at (min)', 'F<50% P0 (min)', 'End', 'Min F (kN)']
crows = lambda ts: [[t, FRAME[t], f"{R[t]['K']:.1f}", f"{R[t]['beta']:.3f}", f"{R[t]['P0']:.0f}", f2(R[t]['etaD']), f2(R[t]['etaF']),
                     f2(R[t]['peak']), nv(R[t]['tpk']), nv(R[t]['t50']), R[t]['endtxt'], f"{R[t]['Fmin']:.0f}"] for t in ts]
LAB = TA[HM]
tc = lambda t: min(R[t]['t50'] or 999, R[t]['end'] or 999)
s0, s1, s2 = R['S0'], R['S1'], R['S2']; cand = [R[t] for t in CAND]
j = lambda xs: ' / '.join(xs)
P2 = (f"With {LAB} section temperatures, the unrestrained W310x97 (S0) reaches the end of the run at {s0['endtxt']}. In the braced building, C3 away "
      f"from the bracing (S1) sees beta = {s1['beta']:.3f}: restraint adds {(s1['peak'] - 1) * 100:.0f}% to the axial force and the column ends at {s1['endtxt']}, "
      f"so a constant-load test represents it well. In the moment frame (S2, beta = {s2['beta']:.3f}, eta fire = {f2(s2['etaF'])}) the force rises to "
      f"{s2['peak']:.2f} P0 at {nv(s2['tpk'])} min before the column sheds load; it falls below 50% P0 at {nv(s2['t50'])} min and ends at {s2['endtxt']}.")
if cand:
    P2 += (f" When the braced bays sit beside C3 ({', '.join(c['t'] for c in cand)}; beta = {j(f2(c['beta']) for c in cand)}), C3 becomes part of a vertical truss: "
           f"the force peaks at {j(f2(c['peak']) for c in cand)} P0 at about {j(nv(c['tpk']) for c in cand)} min, when the column reaches its own buckling "
           f"resistance, and then sheds load to the braces, dropping below 50% P0 at {j(nv(c['t50']) for c in cand)} min while staying in compression "
           f"(minimum {j(f'{c['Fmin']:.0f}' for c in cand)} kN). The bracing layout matters more than the brace size: wind and seismic braces give almost the same C3 history.")
ok = [t for t in SC if tc(t) < 999]; lo = min(ok, key=tc); hi = max(ok, key=tc)
P2 += f" Taking the earlier of failure and the loss of half of P0, the same protected section under the same fire lasts from {tc(lo):g} min ({lo}) to {tc(hi):g} min ({hi}) depending on where it stands in the frame."
t0, t1, t2 = R['T0'], R['T1'], R['T2']
P3 = (f"With {LAB} section temperatures, the encapsulated glulam column under constant load (T0, eta fire = {f2(t0['etaF'])}) ends at {t0['endtxt']} ({t0['why']}). "
      f"Because glulam barely expands, the frame never pushes back: the hybrid force stays at P0 (peak {t1['peak']:.2f} P0) until the residual section can no "
      f"longer carry it. In the 4-storey building (T1, beta = {t1['beta']:.3f}) the frame then takes over part of the load and the run ends at {t1['endtxt']}"
      + (f", {t1['end'] - t0['end']:g} min later than the standard test." if t1['end'] and t0['end'] else '.')
      + f" In the 6-storey point-supported CLT building (T2, beta = {t2['beta']:.3f}, eta fire = {f2(t2['etaF'])}) the force falls below 50% P0 at {nv(t2['t50'])} min and the run ends at {t2['endtxt']}."
      " The reserve a standard test hides is set by beta, not by any load increase, which is the opposite of steel.")
PAIRS = [('S0', 'T0', 'standard test, eta about 1.0'), ('S1', 'T1', 'hybrid, eta about 1.0'), ('S2', 'T2', 'hybrid, eta about 0.5')]
PHEAD = ['Pair', 'eta design S / T', 'eta fire S / T', 'beta S / T', 'Peak F/P0 S / T', 'F<50% P0 (min)', 'End S / T']
PROWS = [[f'{a} / {b} ({n})', f"{f2(R[a]['etaD'])} / {f2(R[b]['etaD'])}", f"{f2(R[a]['etaF'])} / {f2(R[b]['etaF'])}", f"{R[a]['beta']:.3f} / {R[b]['beta']:.3f}",
          f"{R[a]['peak']:.2f} / {R[b]['peak']:.2f}", f"{nv(R[a]['t50'])} / {nv(R[b]['t50'])}", f"{R[a]['endtxt']} / {R[b]['endtxt']}"] for a, b, n in PAIRS]
g0 = (t0['end'] or 180) - (s0['end'] or 180); g1 = (t1['end'] or 180) - (s1['end'] or 180)
P4 = (f"The steel and glulam buildings were designed so that C3 has nearly the same ambient utilization ({'; '.join(f'{a}/{b}: {f2(R[a][chr(101)+'taD'])} / {f2(R[b]['etaD'])}' for a, b, _ in PAIRS)}). "
      f"At the reference fire load the steel column carries a larger share of its capacity (eta fire {f2(s0['etaF'])} vs {f2(t0['etaF'])}), partly because of the "
      "different load ratios and partly because S16 and O86 define resistance differently; the paper must state which eta is matched. Under the same ISO 834 fire "
      f"and the same 15.9 mm Type X protection, the two materials respond to restraint in opposite directions: the steel force rises to {s1['peak']:.2f} P0 (S1) and "
      f"{s2['peak']:.2f} P0 (S2) before shedding, while the glulam force never rises and only sheds as the section chars. In the standard test the glulam column "
      f"lasts {g0:g} min longer ({t0['endtxt']} vs {s0['endtxt']}); with hybrid restraint the gap {'widens' if g1 > g0 else 'narrows'} to {g1:g} min "
      f"({t1['endtxt']} vs {s1['endtxt']}). Equal standard ratings or equal utilization therefore do not imply equal behaviour in the building, and a hybrid test is "
      "the only one of the two that shows the difference.")
PAPERS = [('Paper 2: steel, standard vs hybrid, and what the frame does', CHEAD, crows(SC), P2, 'fig_paper2_steel.png'),
          ('Paper 3: glulam, standard vs hybrid', CHEAD, crows(TC), P3, 'fig_paper3_glulam.png'),
          ('Paper 4: steel vs glulam at equal design utilization', PHEAD, PROWS, P4, 'fig_paper4_pairs.png')]
with open(os.path.join(DAT, 'cross_case_comparison.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['section_thermal_analysis'] + CHEAD)
    for r in crows(SC + TC): w.writerow([LAB] + r)
nh = lambda t: ([x['t'] for x in R[t]['r']['hist']], [x['F'] / R[t]['P0'] for x in R[t]['r']['hist']])
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.6))
for t in SC: a1.plot(*nh(t), color=PCOL[t], lw=1.6, label=t)
a1.axhline(0.5, color='0.6', lw=0.8, ls='--'); a1.set_xlim(0, 180); a1.set_xlabel('time (min), ISO 834 fire'); a1.set_ylabel('C3 force F/P0'); a1.legend(fontsize=8, ncol=2)
for t in SC:
    a2.plot(R[t]['beta'], tc(t) if tc(t) < 999 else 180, 'o', ms=8, color=PCOL[t]); a2.annotate(t, (R[t]['beta'], tc(t) if tc(t) < 999 else 180), xytext=(6, 4), textcoords='offset points', fontsize=8)
a2.set_ylim(0, 195); a2.set_xlabel('restraint ratio beta'); a2.set_ylabel('failure or F < 50% P0 (min)')
save(fig, 'fig_paper2_steel.png', f'Paper 2 draft: steel cases under the same ISO 834 fire ({LAB}). Left: C3 force normalised by P0. Right: restraint ratio against the earlier of failure and the force dropping below 50% P0.')
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.4))
for t in TC: a1.plot(*nh(t), color=PCOL[t], lw=1.6, label=t)
a1.axhline(0.5, color='0.6', lw=0.8, ls='--'); a1.set_xlim(0, 180); a1.set_ylim(0, 1.1); a1.set_xlabel('time (min), ISO 834 fire'); a1.set_ylabel('C3 force F/P0'); a1.legend(fontsize=8)
lg = max((R[t]['r'] for t in TC), key=lambda r: r['hist'][-1]['t'])
a2.plot([x['t'] for x in lg['hist']], [x.get('dc') for x in lg['hist']], color='#b5651d', lw=1.6); a2.axvline(40, color='0.6', lw=0.8, ls='--')
a2.set_xlim(0, 180); a2.set_xlabel('time (min)'); a2.set_ylabel('char depth (mm)')
save(fig, 'fig_paper3_glulam.png', f'Paper 3 draft: glulam cases under the same ISO 834 fire ({LAB}). Left: C3 force normalised by P0. Right: char depth; dashed line: board fall-off assumed at 40 min.')
fig, axs = plt.subplots(1, 3, figsize=(11, 3.2), sharey=True)
for ax, (a, b, n) in zip(axs, PAIRS):
    ax.plot(*nh(a), color=C_EN, lw=1.6, label='steel W310x97'); ax.plot(*nh(b), color='#b5651d', lw=1.6, label='glulam 297x298')
    ax.axhline(0.5, color='0.6', lw=0.8, ls='--'); ax.set_xlim(0, 180); ax.set_title(f'{a} vs {b}: {n}', fontsize=9, loc='left'); ax.set_xlabel('time (min)')
axs[0].set_ylabel('F/P0'); axs[0].legend(fontsize=8)
save(fig, 'fig_paper4_pairs.png', f'Paper 4 draft: steel and glulam C3 at matched design utilization, same ISO 834 fire and 15.9 mm Type X protection ({LAB}).')

# ---------------- text ----------------
TITLE = 'HFT planning: virtual hybrid fire tests of column C3'
INTRO = ('Fire exposure is the ISO 834 standard fire, four sides, in every case. The section thermal analysis is either '
         'the EN simplified code method (EN 1993-1-2 lumped steel temperature, EN 1995-1-2 char depth) or 2D heat transfer '
         '(heat.py, verified against Code_Aster). The default results use 2D heat transfer. The building is condensed to an '
         'axial restraint K at the C3 interface (linear, or nonlinear for S1W/S1E/S1V with braces that buckle and yield). '
         'Reference load D + 0.25L + 0.25S.')
HEAD = ['Case', 'Section thermal analysis', 'K (kN/mm)', 'P0 (kN)', 'Peak (kN)', 'at (min)', '50% P0 (min)', 'End (min)']
ROWS = [[s['case'], s['section_thermal_analysis'], f"{s['K_kN_per_mm']:.1f}", str(s['P0_kN']), str(s['Fmax_kN']), str(s['t_peak_min']),
         str(s['t50_min'] or '—'), str(s['end_min'])] for s in summary]
CASE_LINES = [f'{t}: {DESC[t]}' for t in CASES]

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
    d.add_heading(ttl, 2); d.add_picture(os.path.join(FIG, fg), width=Inches(6.3)); d.add_paragraph(dict(figs)[fg]).italic = True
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
    story += [KeepTogether([Paragraph(ttl, ss['Heading3']), pimg(os.path.join(FIG, fg)), Paragraph('<i>' + dict(figs)[fg] + '</i>', ss['BodyText'])]), Spacer(1, 4)]
    tt = Table([hd] + rw, repeatRows=1)
    tt.setStyle(TableStyle([('FONTSIZE', (0, 0), (-1, -1), 6), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e8eaf2')), ('GRID', (0, 0), (-1, -1), 0.25, colors.grey)]))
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
    L += [r'\subsection*{' + tex(ttl) + '}', r'\begin{figure}[h]\centering', r'\includegraphics[width=\textwidth]{figures/' + fg + '}', r'\caption{' + tex(dict(figs)[fg]) + '}', r'\end{figure}',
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
