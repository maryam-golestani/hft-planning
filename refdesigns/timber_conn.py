"""Ductile brace connections for the timber braced frames (O86:24 12.4; NBC 2020 Table 4.1.8.9 'braced frames with
ductile connections', required above 15 m): single central knife plate 12.7 mm 350W, A307 dowels in double shear.
Ductile = the yield resistance N_r governs (N_r <= brittle P_r = min(row shear, group tear-out, net tension)), and
P_f <= N_r. Searches dowel diameter, end distance and spacing for the fewest dowels; braces whose section cannot
host a ductile connection are flagged with the smallest section that can.

    python timber_conn.py TA4_P TA4_C TB8_3200_P TB8_3200_C      (updates out/timber_<key>.json: 'ductile_conn')
"""
import json, math, sys
from timber_frame import GR, COLS


def conn(Pf, b, d, KD=1.15, dF=19.05, aL_k=7, SP_k=4, tp=12.7, G=0.49):
    t1 = (b - tp - 2.0) / 2.0
    if t1 < 2 * dF: return None
    f1 = 50 * G * (1 - 0.01 * dF) * KD
    f2 = 3.0 * 450.0
    My = dF ** 3 * 310.0 / 6
    a_ = f1 * dF * t1; c_ = 0.5 * f2 * dF * tp
    r = math.sqrt(f1 * f2 * dF / (f1 + f2) * My)
    nu = min(a_, c_, r + f1 * dF * t1 / 5, 2 * r)
    mode = min((a_, 'a'), (c_, 'c'), (r + f1 * dF * t1 / 5, 'd'), (2 * r, 'g'))[1]
    SQ = 3 * dF; eP = max(1.5 * dF, SQ / 2); SP = SP_k * dF; aL = max(aL_k * dF, 50.0)
    fv, ftn = GR['16c-E']['fv'] * KD, GR['16c-E']['ftn'] * KD
    best = None
    for nR in range(1, int((d - 2 * eP) // SQ) + 2):
        hp = (nR - 1) * SQ + 2 * eP
        if hp > d: break
        An = b * d - (tp + 2.0) * hp - nR * (dF + 1.6) * (b - tp - 2.0)
        if An < 0.75 * b * d: break
        for nc in range(1, 16):
            nF = nR * nc
            Nr = 0.8 * nu * 2 * nF
            PRij = 1.2 * fv * 0.65 * t1 * nc * min(aL, SP)
            PRr = 2 * 0.7 * PRij * nR
            A_pg = t1 * max(0.0, (nR - 1) * (SQ - dF - 1.6))
            PGr = 2 * 0.7 * (PRij + ftn * A_pg) if nR > 1 else PRr
            Pr = min(PRr, PGr, 0.9 * ftn * An)
            if Pf <= Nr <= Pr:
                c = dict(dowel=dF, nR=nR, nc=nc, n=nF, aL=round(aL), SP=round(SP), Nr=round(Nr / 1e3), Pr_brittle=round(Pr / 1e3),
                         mode=mode, length=round(aL + (nc - 1) * SP))
                if best is None or (nF, c['length']) < (best['n'], best['length']): best = c
                break
    return best


def design(Pf, b, d):
    best = None
    for dF in (12.7, 15.875, 19.05, 22.225):
        for aL_k in (7, 10, 14):
            for SP_k in (4, 6, 8):
                c = conn(Pf, b, d, dF=dF, aL_k=aL_k, SP_k=SP_k)
                if c and (best is None or (c['n'] * c['dowel'] ** 2, c['length']) < (best['n'] * best['dowel'] ** 2, best['length'])):
                    best = c
    return best


if __name__ == '__main__':
    for key in sys.argv[1:]:
        p = f'out/timber_{key}.json'; r = json.load(open(p)); out = {}
        for g, P in r['brace_force'].items():
            b, d = map(int, r['sections']['br'][g].split('x'))
            c = design(P * 1e3, b, d)
            if c is None:      # smallest brace section that can host a ductile connection
                for bb, dd in COLS:
                    if bb * dd >= b * d and design(P * 1e3, bb, dd):
                        c = dict(design(P * 1e3, bb, dd), needs_section=f'{bb}x{dd}'); break
            out[g] = c
        r['ductile_conn'] = out
        json.dump(r, open(p, 'w'), indent=1, default=str)
        print(key, {g: (c['n'], f"{c['dowel']:.1f}mm", c.get('needs_section', 'ok')) if c else None for g, c in out.items()})
