"""2D section heat transfer for the C3 specimens (quarter-symmetric implicit finite differences, numpy only).

Alternative to the simplified heating in fire.py (EN 1993-1-2 lumped steel, EN 1995-1-2 charring).
  steel : W310x97 in a 15.9 mm Type X gypsum board box; cavity between flanges as air with an
          equivalent radiative conductivity; four-sided ISO 834 exposure.
  glulam: 297 x 298 mm Spruce-Pine glulam with 15.9 mm Type X directly fixed; boards fall off at
          t_f = 40 min (same assumption as the EN path); char front = 300 C isotherm.
Properties: steel EN 1993-1-2; timber EN 1995-1-2 Annex B (effective, includes cracking/moisture,
calibrated for standard fire); gypsum Type X simplified literature values (dehydration as an
apparent specific-heat peak 100-150 C), not fitted to any test.
Boundary: h_c = 25 W/m2K, emissivity 0.8 (gypsum/char), 0.7 (bare steel); unexposed sides by symmetry.
    python heat.py            -> out/heat.json and prints summary
"""
import json, math, os, sys
import numpy as np

SIG = 5.67e-8


def iso834(t_min):
    return 20.0 + 345.0 * math.log10(8.0 * t_min + 1.0)


def interp(T, xs, ys):
    return np.interp(T, xs, ys)


# ---- materials: return k (W/mK), rho*c (J/m3K) as arrays of T ----
def steel(T):
    k = np.where(T < 800, 54 - 3.33e-2 * T, 27.3)
    c = np.where(T < 600, 425 + 0.773 * T - 1.69e-3 * T**2 + 2.22e-6 * T**3,
        np.where(T < 735, 666 + 13002 / (738 - np.minimum(T, 734.9)),
        np.where(T < 900, 545 + 17820 / (np.maximum(T, 735.1) - 731), 650)))
    return k, 7850 * c


GT = [20, 100, 150, 200, 400, 600, 800, 1000, 1200]
def gypsum(T):
    k = interp(T, GT, [0.25, 0.25, 0.12, 0.12, 0.13, 0.17, 0.25, 0.45, 0.70])
    rho = 700 * interp(T, [20, 100, 150, 1200], [1.0, 1.0, 0.84, 0.82])
    c = 950 + interp(T, [20, 95, 105, 125, 145, 155, 1200], [0, 0, 16000, 16000, 3000, 0, 0])  # dehydration
    return k, rho * c


TT = [20, 99, 99.5, 120, 120.5, 200, 250, 300, 350, 400, 600, 800, 1200]
TK = [0.12, 0.133, 0.133, 0.137, 0.137, 0.15, 0.123, 0.097, 0.07, 0.077, 0.09, 0.35, 1.5]
TC = [1530, 1770, 13600, 13500, 2120, 2000, 1620, 710, 850, 1000, 1400, 1650, 1650]
TR = [1.12, 1.12, 1.12, 1.0, 1.0, 1.0, 0.93, 0.76, 0.52, 0.38, 0.28, 0.26, 0.0]
def timber(T, rho0=470.0):
    k = interp(T, TT, TK)
    rc = rho0 * np.maximum(interp(T, TT, TR), 0.05) * interp(T, TT, TC)
    return k, rc


def cavity(T, gap=0.1):
    """air cavity between flanges: equivalent conductivity from radiation across ~gap (m)"""
    Tk = T + 273.0
    return 0.03 + 4 * SIG * 0.7 * Tk**3 * gap / 2, 1.2 * 1000 + 0 * T


def build(spec, dx):
    """material id grid on the quarter section (origin at section centre). ids: 0 none(gas), 1 steel, 2 gypsum, 3 timber, 4 cavity
    spec 'steel2': W310x97 in two layers of 15.9 mm Type X (12-storey steel cases, M 2026-12-04)"""
    hp = 0.0159 * (2 if spec == 'steel2' else 1)
    spec = 'steel' if spec == 'steel2' else spec
    if spec == 'steel':
        d, b, tf, tw = 0.308, 0.305, 0.0154, 0.0099
        W, H = b / 2 + hp, d / 2 + hp
    else:
        b, d = 0.297, 0.298
        W, H = b / 2 + hp, d / 2 + hp
    nx, ny = int(round(W / dx)), int(round(H / dx))
    x = (np.arange(nx) + 0.5) * dx; y = (np.arange(ny) + 0.5) * dx
    X, Y = np.meshgrid(x, y, indexing='ij')
    m = np.zeros((nx, ny), int)
    if spec == 'steel':
        m[:] = 4
        m[(X <= b / 2) & (Y >= d / 2 - tf) & (Y <= d / 2)] = 1        # flange
        m[(X <= tw / 2) & (Y <= d / 2)] = 1                            # web
        m[(X > b / 2) | (Y > d / 2)] = 2                               # board box
    else:
        m[:] = 3
        m[(X > b / 2) | (Y > d / 2)] = 2
    return m, nx, ny, X, Y


def _thomas(a, b, c, d):
    """solve many tridiagonal systems along axis 0: a sub, b diag, c super (a[0], c[-1] unused)"""
    n = b.shape[0]; cp = np.empty_like(b); dp = np.empty_like(d)
    cp[0] = c[0] / b[0]; dp[0] = d[0] / b[0]
    for i in range(1, n):
        den = b[i] - a[i] * cp[i - 1]
        cp[i] = c[i] / den; dp[i] = (d[i] - a[i] * dp[i - 1]) / den
    x = np.empty_like(d); x[-1] = dp[-1]
    for i in range(n - 2, -1, -1):
        x[i] = dp[i] - cp[i] * x[i + 1]
    return x


def run(spec, tmax=180.0, dx=None, dt=2.0, tf_board=None, gas=iso834):
    """implicit line-by-line (x then y) finite differences: unconditionally stable, numpy only.
    Properties and radiation are lagged one step (dt = 2 s)."""
    dx = dx or 0.0159 / 6   # six cells through the gypsum board
    m, nx, ny, X, Y = build(spec, dx)
    spec = 'steel' if spec == 'steel2' else spec
    if tf_board is None:
        tf_board = 40.0 if spec == 'glulam' else 1e9
    T = np.full((nx, ny), 20.0)
    out = []; fell = False

    def props(T, m):
        k = np.zeros_like(T); rc = np.ones_like(T)
        for mid, f in ((1, steel), (2, gypsum), (3, timber), (4, cavity)):
            s = m == mid
            if s.any():
                kk, cc = f(T[s]); k[s] = kk; rc[s] = cc
        return k, rc

    def record(t, Tg, T, m):
        rec = dict(t=round(t / 60, 3), Tg=round(Tg, 1))
        if spec == 'steel':
            st = m == 1
            fl = st & (Y >= 0.308 / 2 - 0.0154); wb = st & ~fl
            rec.update(T=round(float(T[st].mean()), 1), Tfl=round(float(T[fl].mean()), 1), Tweb=round(float(T[wb].mean()), 1))
        else:
            bx = int(round(0.297 / 2 / dx)); by = int(round(0.298 / 2 / dx))
            cx = np.sum(T[:bx, 0] >= 300) * dx * 1000; cy = np.sum(T[0, :by] >= 300) * dx * 1000
            core = T[(m == 3) & (T < 300)]
            rec.update(dc=round(float((cx + cy) / 2), 1), Tcore=round(float(T[0, 0]), 1),
                       Tres=round(float(core.mean()) if core.size else 300.0, 1))
        return rec

    def sweep(T, kf, ex, rc, Tg, solid, eps):
        """implicit along axis 0. kf: face conductance/dx2 between i and i+1 (n-1, m); ex: exposed faces count"""
        Tk, Tgk = T + 273.0, Tg + 273.0
        h = (25 + eps * SIG * (Tgk**2 + Tk**2) * (Tgk + Tk)) * ex / dx
        lo = np.zeros_like(T); up = np.zeros_like(T)
        lo[1:] = -kf; up[:-1] = -kf
        dg = rc / dt + h - lo - up
        rhs = rc / dt * T + h * Tg
        dg = np.where(solid, dg, 1.0); rhs = np.where(solid, rhs, Tg)
        lo = np.where(solid, lo, 0.0); up = np.where(solid, up, 0.0)
        return _thomas(lo, dg, up, rhs)

    nsteps = int(round(tmax * 60 / dt)); per_min = int(round(60 / dt))
    out.append(record(0.0, 20.0, T, m))
    for n in range(1, nsteps + 1):
        t = n * dt
        if not fell and t > tf_board * 60:
            fell = True; m = m.copy(); m[m == 2] = 0
        Tg = gas(t / 60)
        solid = m > 0
        eps = np.where(m == 1, 0.7, 0.8)
        k, rc = props(T, m)
        kx = np.where(solid[1:] & solid[:-1], 2 * k[1:] * k[:-1] / (k[1:] + k[:-1] + 1e-12), 0) / dx**2
        ex = np.zeros((nx, ny)); ex[-1] += solid[-1]; ex[:-1] += solid[:-1] & ~solid[1:]
        T = sweep(T, kx, ex, rc, Tg, solid, eps)
        k, rc = props(T, m)
        kyT = np.where(solid[:, 1:] & solid[:, :-1], 2 * k[:, 1:] * k[:, :-1] / (k[:, 1:] + k[:, :-1] + 1e-12), 0).T / dx**2
        ey = np.zeros((nx, ny)); ey[:, -1] += solid[:, -1]; ey[:, :-1] += solid[:, :-1] & ~solid[:, 1:]
        T = sweep(T.T, kyT, ey.T, rc.T, Tg, solid.T, eps.T).T
        if n % per_min == 0:
            out.append(record(t, Tg, T, m))
    return out


if __name__ == '__main__':
    os.makedirs('out', exist_ok=True)
    res = {}
    for spec in ('steel', 'steel2', 'glulam'):
        r = run(spec)
        res[spec] = r
        if spec != 'glulam':
            print(spec, [(x['t'], x['T']) for x in r if x['t'] in (30, 60, 90, 120)], flush=True)
        else:
            print('glulam', [(x['t'], x['dc']) for x in r if x['t'] in (30, 60, 90, 120)], flush=True)
    json.dump(res, open('out/heat.json', 'w'), separators=(',', ':'))
