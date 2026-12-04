"""Ambient analyses: unit load cases D, L, S, W(+X), NBC 2020 combinations, member checks
(CSA S16-24 / CSA O86-19, simplified), C3 axial load, drift and the C3 unit-force field.
Writes out/ambient_<key>.json."""
import json, math, sys
import openseespy.opensees as ops
from model import *

PHI = 0.9; FY = 350.0
COMBOS = {
    'C1 1.4D': {'D': 1.4},
    'C2 1.25D+1.5L+1.0S': {'D': 1.25, 'L': 1.5, 'S': 1.0},
    'C3 1.25D+1.5S+1.0L': {'D': 1.25, 'L': 1.0, 'S': 1.5},
    'C4 1.25D+1.4W+0.5L (+X)': {'D': 1.25, 'L': 0.5, 'W': 1.4},
    'C5 0.9D+1.4W (+X)': {'D': 0.9, 'W': 1.4},
    'Fire D+0.25L+0.25S': {'D': 1.0, 'L': 0.25, 'S': 0.25},   # reference (realistic, arbitrary-point-in-time live load)
    'Fire D+0.5L+0.25S': {'D': 1.0, 'L': 0.5, 'S': 0.25},     # NBC Commentary A / ASCE 7 code fire load
    'Fire D+L+0.25S': {'D': 1.0, 'L': 1.0, 'S': 0.25},        # full specified live load (upper bound)
}
# wind in the other directions (NBC 2020, Case A; W includes notional loads and U2, see lateral.py), appended so the
# first eight indices stay the same for the tool
for _g, _n in (({'D': 1.25, 'L': 0.5}, 'C4 1.25D+1.4W+0.5L'), ({'D': 0.9}, 'C5 0.9D+1.4W')):
    COMBOS[_n + ' (-X)'] = dict(_g, W=-1.4)
    COMBOS[_n + ' (+Y)'] = dict(_g, Wy=1.4)
    COMBOS[_n + ' (-Y)'] = dict(_g, Wy=-1.4)
SEIS = {}
for _sx, _d, _c, _t in ((1, '+X', 'Ex', 'Tx'), (-1, '-X', 'Ex', 'Tx'), (1, '+Y', 'Ey', 'Ty'), (-1, '-Y', 'Ey', 'Ty')):
    for _st in (1, -1):
        SEIS[f"C6 1.0D+0.5L+0.25S+1.0E ({_d}, {'+' if _st > 0 else '-'}T)"] = {'D': 1.0, 'L': 0.5, 'S': 0.25, _c: _sx, _t: _st}


def combos_for(key):
    c = dict(COMBOS)
    if 'Ex' in LAT.get(key, {}):
        c.update(SEIS)
    return c


KD_SHORT = 1.15


def s16_Cr(A, r, KL, Fy=FY):
    lam = KL / r * math.sqrt(Fy / (math.pi ** 2 * E_S))
    return PHI * A * Fy * (1 + lam ** 2.68) ** (-1 / 1.34)


def o86_col(sec, L, KD):
    s = SEC[sec]; A = s['A']; d = min(s['b'], s['d'])
    Z = s['b'] * s['d'] * L / 1e9
    KZcg = min(1.0, 0.68 * Z ** -0.13); Fc = 25.2 * KD
    Kc = 1 / (1 + Fc * KZcg * (L / d) ** 3 / (35 * 0.87 * 10300))
    Pr = 0.8 * Fc * A * KZcg * Kc
    S = s['b'] * s['d'] ** 2 / 6
    Mr = 0.9 * 25.6 * KD * S
    PE = math.pi ** 2 * 0.87 * 10300 * s['Ix'] / L ** 2
    return Pr, Mr, PE


def gnodes(R):
    """grid nodes, then extra floor nodes (EBF link ends), in a fixed order"""
    return sorted(R.grid.values()) + [t for k in sorted(R.extra) for t in R.extra[k]]


def run_case(key, f, N=None, conn=None):
    R = build(key, N=N, conn=conn, cases=f); solve()
    disp = {t: ops.nodeDisp(t)[:3] for t in gnodes(R)}
    rot = {e['tag']: ops.nodeDisp(e['n1'])[3:6] + ops.nodeDisp(e['n2'])[3:6] for e in R.elems if e['kind'] not in ('brace', 'wall')}
    forces = {}
    for e in R.elems:
        if e['kind'] in ('brace', 'wall'):
            forces[e['tag']] = dict(N=ops.basicForce(e['tag'])[0])
            continue
        gf = ops.eleResponse(e['tag'], 'globalForce')
        gfi = [round(v / 1e3, 2) for v in gf[:3]] + [round(v / 1e6, 2) for v in gf[3:6]]  # i-end forces on the member (kN, kNm), global axes
        lf = ops.eleResponse(e['tag'], 'localForce')
        N_ = -lf[0]  # tension positive
        if e['kind'] in ('col', 'spec'):
            forces[e['tag']] = dict(N=N_, My=max(abs(lf[4]), abs(lf[10])), Mz=max(abs(lf[5]), abs(lf[11])), gi=gfi)
        else:
            w = sum(f.get(c, 0.0) * e['w'].get(c, 0.0) for c in ('D', 'L', 'S'))
            Mi, Mj = lf[4], -lf[10]
            Mm = w * e['L'] ** 2 / 8 + (Mi + Mj) / 2
            forces[e['tag']] = dict(N=N_, Mi=Mi, Mj=Mj, Mm=Mm, V=(lf[2] if e.get('link') else max(abs(lf[2]), abs(lf[8]))), gi=gfi)
    react = 0.0
    ops.reactions()
    for i in range(R.b['nx'] + 1):
        for j in range(R.b['ny'] + 1):
            hx = 2 if R.b['sys'] in ('braced', 'mf') else 1
            react += ops.nodeReaction(R.grid[(i * hx, j, 0)], 3)
    return R, disp, forces, react, rot


def llr_col(R, e):
    i, j, k = e['grid']; b = R.b
    fx = 0.5 if i in (0, b['nx']) else 1.0; fy = 0.5 if j in (0, b['ny']) else 1.0
    B = b['sx'] * b['sy'] / 1e6 * fx * fy * (R.N - k)
    return min(1.0, 0.3 + math.sqrt(9.8 / B)) if B > 20 else 1.0


def analyse(key, N=None, conn=None):
    unit = {}
    CB = combos_for(key)
    ucs = ['D', 'L', 'S', 'W', 'Wy'] + (['Ex', 'Ey', 'Tx', 'Ty'] if 'Ex' in LAT.get(key, {}) else [])
    for c in ucs:
        R, disp, forces, react, rot = run_case(key, {c: 1.0}, N=N, conn=conn)
        unit[c] = dict(disp=disp, forces=forces, react=react, rot=rot)
    # KD for glulam gravity combos from C3 dead/live ratio
    c3e = next(e for e in R.elems if e['kind'] == 'spec')
    PD = -unit['D']['forces'][c3e['tag']]['N']; PL = -unit['L']['forces'][c3e['tag']]['N'] * llr_col(R, c3e); PS = -unit['S']['forces'][c3e['tag']]['N']
    KDg = max(0.65, 1 - 0.5 * math.log10(PD / (PL + PS))) if PD > PL + PS else 1.0
    out = dict(key=key, N=R.N, combos=list(CB), cf=CB, KDg=KDg)
    res = {e['tag']: {} for e in R.elems}
    c3 = {}
    for cn, f in CB.items():
        KD = {'C1': 0.65, 'C2': KDg, 'C3': KDg, 'C4': KD_SHORT, 'C5': KD_SHORT, 'C6': 1.0, 'Fi': 1.0}[cn[:2]]
        for e in R.elems:
            t = e['tag']; k = e['kind']
            def comb(q):
                v = 0.0
                for c, fc in f.items():
                    x = unit[c]['forces'][t].get(q, 0.0)
                    if c == 'L':
                        x *= e.get('llr', 1.0)
                    v += fc * x
                return v
            if k in ('col', 'spec'):
                e['llr'] = llr_col(R, e)
            elif k == 'girder':
                e['llr'] = 0.82
            Nn = comb('N')
            if k == 'wallv':   # CLT wall vertical strip: force reported, checked in lateral.py (not a glulam column)
                res[t][cn] = (0.0, round(Nn / 1e3, 1), 0.0); continue
            if k in ('brace', 'wall'):
                if k == 'wall':
                    u = 0.0
                else:
                    s = SEC[e['sec']]
                    if e.get('ten'):   # tension-only pair modelled with A/2 each: tension diagonal carries 2N, the other is slack
                        Nn = max(0.0, 2 * Nn)
                    u = (-Nn / s16_Cr(s['A'], s['r'], e['L'])) if Nn < 0 else Nn / (PHI * s['A'] * FY)
                res[t][cn] = (round(u, 3), round(Nn / 1e3, 1), 0.0); continue
            if k in ('col', 'spec'):
                My, Mz = comb('My'), comb('Mz')
                # moments: combine per case magnitudes conservatively
                My = sum(abs(fc * unit[c]['forces'][t]['My']) for c, fc in f.items())
                Mz = sum(abs(fc * unit[c]['forces'][t]['Mz']) for c, fc in f.items())
                if E_S == SEC[e['sec']]['E']:
                    s = SEC[e['sec']]
                    Cr = s16_Cr(s['A'], min(s['rx'], s['ry']), e['L'])
                    u = max(0.0, -Nn) / Cr + 0.85 * My / (PHI * s['Zx'] * FY) + 0.6 * Mz / (PHI * s['Zy'] * FY)
                    if k == 'spec' and e['sec'] == 'W310x97':   # the specimen is Class 3 (flange b/2t 9.9 > 9.09): elastic moduli
                        u = c3_class3_util(e['sec'], e['L'], max(0.0, -Nn), My, Mz)
                else:
                    Pr, Mr, PE = o86_col(e['sec'], e['L'], KD)
                    P = max(0.0, -Nn)
                    u = max(P / Pr, (P / Pr) ** 2 + (My + Mz) / Mr / max(0.05, 1 - P / PE))
                res[t][cn] = (round(u, 3), round(Nn / 1e3, 1), round((My + Mz) / 1e6, 1))
                if k == 'spec':
                    c3[cn] = dict(P=-Nn / 1e3, M=(My + Mz) / 1e6, u=u)
                continue
            Ms = [comb('Mi'), comb('Mm'), comb('Mj')]
            M = max(abs(x) for x in Ms)
            s = SEC[e['sec']]
            if s['E'] == E_S:
                Mr = PHI * s['Zx'] * FY
                if e.get('link'):   # EBF shear link: shear governs
                    Vf = abs(comb('V'))
                    res[t][cn] = (round(max(max(abs(x) for x in Ms) / Mr, Vf / (PHI * 0.55 * s['w'] * s['d'] * FY)), 3), round(Nn / 1e3, 1), round(max(abs(x) for x in Ms) / 1e6, 1))
                    continue
            elif e['sec'].startswith('GL'):
                Mr = 0.9 * 25.6 * KD * s['b'] * s['d'] ** 2 / 6 * 0.98
            else:
                Mr = s['Mr_per_m'] * KD * s['w'] / 1000
            u = M / Mr if not (k == 'clt' and key == 'T01') else 0.0  # T01 CLT strips are stiffness-only
            res[t][cn] = (round(u, 3), round(Nn / 1e3, 1), round(M / 1e6, 1))
    # drift under SLS wind (Iw = 0.75), both directions, plan corner (0, 0)
    hx = 2 if R.b['sys'] in ('braced', 'mf') else 1
    ux = [unit['W']['disp'][R.grid[(0, 0, k)]][0] for k in range(R.N + 1)]
    uy = [unit['Wy']['disp'][R.grid[(0, 0, k)]][1] for k in range(R.N + 1)]
    drift = 0.75 * max(max(abs(ux[k] - ux[k - 1]), abs(uy[k] - uy[k - 1])) / H for k in range(1, R.N + 1))
    # C3 unit force field (removed column, +1 kN up at C3 top) for superposition
    Kc3, R2 = c3_stiffness(key, N=N, conn=conn)
    ufield = {t: ops.nodeDisp(t)[:3] for t in gnodes(R2)}
    def ckey(e, RR):
        a_, b_ = e.get('ends', (e['n1'], e['n2']))
        return (e['kind'] if e['kind'] != 'spec' else 'col', tuple(round(v) for v in RR.nodes[a_]), tuple(round(v) for v in RR.nodes[b_]))
    uforce = {}; urot = {}
    for e in R2.elems:
        if e['kind'] not in ('brace', 'wall'):
            urot[ckey(e, R2)] = ops.nodeDisp(e['n1'])[3:6] + ops.nodeDisp(e['n2'])[3:6]
        if e['kind'] in ('brace', 'wall'):
            uforce[ckey(e, R2)] = ops.basicForce(e['tag'])[0]
        else:
            lf = ops.eleResponse(e['tag'], 'localForce')
            uforce[ckey(e, R2)] = -lf[0] if e['kind'] in ('col', 'spec') else max(abs(lf[4]), abs(lf[10])) / 1e3
    out.update(c3=c3, Kc3=Kc3, drift=drift, roof_ux=ux[-1], react={c: unit[c]['react'] / 1e3 for c in unit})
    # geometry (m) and topology for the viewer, grid nodes only
    nid = {t: i for i, t in enumerate(gnodes(R))}
    def gnode(t):
        if t in nid: return nid[t]
        # aux spring node: map to its grid node by coordinates
        xyz = R.nodes[t]
        for g in R.grid.values():
            if R.nodes[g] == xyz: return nid[g]
    out['nodes'] = [[round(v / 1000, 3) for v in R.nodes[t]] for t in gnodes(R)]
    out['elems'] = []
    for e in R.elems:
        a, b2 = e.get('ends', (e['n1'], e['n2']))
        d = dict(k=e['kind'], s=e['sec'], a=gnode(a), b=gnode(b2), r=[res[e['tag']][c] for c in COMBOS], uf=round(uforce.get(ckey(e, R), 0.0), 3))
        # unit load-case member forces for the 2D diagrams: braces axial N (kN, tension +); frame members i-end forces (global)
        d['f'] = {c: (round(unit[c]['forces'][e['tag']]['N'] / 1e3, 2) if e['kind'] in ('brace', 'wall') else unit[c]['forces'][e['tag']]['gi']) for c in unit}
        if e.get('llr', 1.0) != 1.0: d['llr'] = round(e['llr'], 3)
        if e.get('ten'): d['t'] = 1          # tension-only brace (W1, W2)
        if e.get('link'): d['lk'] = 1        # EBF shear link (E2)
        if e['kind'] not in ('brace', 'wall'):
            d['q'] = {c: [round(v, 7) for v in unit[c]['rot'][e['tag']]] for c in unit}
            d['uq'] = [round(v * 1000, 7) for v in urot.get(ckey(e, R), [0.0] * 6)]
            if e['w']:
                d['w'] = {c: round(v, 4) for c, v in e['w'].items() if v}
                d['EI'] = SEC[e['sec']]['E'] * SEC[e['sec']]['Ix']
        out['elems'].append(d)
    out['disp'] = {c: [[round(v, 2) for v in unit[c]['disp'][t]] for t in gnodes(R)] for c in unit}
    out['ufield'] = [[round(v * 1000, 4) for v in ufield.get(t, (0, 0, 0))] for t in gnodes(R)]  # mm per MN
    return out


if __name__ == '__main__':
    import os
    os.makedirs('out', exist_ok=True)
    for key in (sys.argv[1:] or ['S01', 'S2', 'T01', 'T2']):
        o = analyse(key)
        json.dump(o, open(f'out/ambient_{key}.json', 'w'), separators=(',', ':'))
        gov = {}
        for e in o['elems']:
            u = max(r[0] for r in e['r'][:5]); gov[e['k']] = max(gov.get(e['k'], 0), u)
        print(key, 'N', o['N'], 'K', round(o['Kc3'], 2), 'KDg', round(o['KDg'], 3), 'drift 1/', round(1 / o['drift']), 'react kN', {c: round(v) for c, v in o['react'].items()})
        print('   C3', {c: (round(v['P']), round(v['M'], 1), round(v['u'], 3)) for c, v in o['c3'].items()})
        print('   max util by kind', {k: round(v, 2) for k, v in gov.items()})
