"""CSA S16-24 member checks used by seismic_design.py (units N, mm, MPa).

Clause references are to CSA S16:24. Sections come from model.SEC (CISC properties).
"""
import math

E, G = 200000.0, 77000.0
FY, PHI = 350.0, 0.9
SQ = math.sqrt(FY)


# ---------- classification (Tables 1 and 2) ----------
def w_class(s, Cf=0.0, fy=FY):
    """Class of a W shape as a beam-column (Table 2), strong-axis bending; Cf compression (N)."""
    sq = math.sqrt(max(fy, 350.0))
    bt = s['b'] / (2 * s['t'])
    fl = 1 if bt <= 145 / sq else 2 if bt <= 170 / sq else 3 if bt <= 250 / sq else 4
    h = s['d'] - 2 * s['t']; hw = h / s['w']
    r = max(0.0, Cf) / (PHI * s['A'] * fy)
    lim = [1100 / sq * (1 - 0.39 * r), 1700 / sq * (1 - 0.61 * r), 1900 / sq * (1 - 0.65 * r)]
    wb = 1 if hw <= lim[0] else 2 if hw <= lim[1] else 3 if hw <= lim[2] else 4
    return max(fl, wb)


def w_compact_axial(s, fy=FY):
    """Table 1: non-slender in axial compression."""
    sq = math.sqrt(fy)
    return s['b'] / (2 * s['t']) <= 250 / sq and (s['d'] - 2 * s['t']) / s['w'] <= 670 / sq


# ---------- compression (13.3.1) ----------
def Cr_w(s, KLx, KLy, KLz=None, fy=FY, phi=PHI, n=1.34):
    Fex = math.pi ** 2 * E / (KLx / s['rx']) ** 2
    Fey = math.pi ** 2 * E / (KLy / s['ry']) ** 2
    KLz = KLz or max(KLx, KLy)
    ro2 = s['rx'] ** 2 + s['ry'] ** 2
    Fez = (math.pi ** 2 * E * s['Cw'] / KLz ** 2 + G * s['J']) / (s['A'] * ro2)
    Fe = min(Fex, Fey, Fez)
    lam = math.sqrt(fy / Fe)
    return phi * s['A'] * fy * (1 + lam ** (2 * n)) ** (-1 / n)


def Cr_hss(s, KL, fy=FY, phi=PHI, n=1.34):
    lam = KL / s['r'] * math.sqrt(fy / (math.pi ** 2 * E))
    return phi * s['A'] * fy * (1 + lam ** (2 * n)) ** (-1 / n)


# ---------- flexure (13.5, 13.6) ----------
def omega2_linear(kappa):
    """13.6.1(a): linear moment diagram, kappa > 0 double curvature."""
    return min(2.5, 1.75 + 1.05 * kappa + 0.3 * kappa ** 2)


def Mrx(s, L, w2=1.0, cls=2, fy=FY, phi=PHI):
    """strong-axis Mr including lateral-torsional buckling over unbraced length L."""
    Mp, My = s['Zx'] * fy, s['Sx'] * fy
    Mu = w2 * math.pi / L * math.sqrt(E * s['Iy'] * G * s['J'] + (math.pi * E / L) ** 2 * s['Iy'] * s['Cw'])
    Mc = Mp if cls <= 2 else My
    if Mu > 0.67 * Mc:
        return min(phi * Mc, 1.15 * phi * Mc * (1 - 0.28 * Mc / Mu))
    return phi * Mu


def Mrx_inplane(s, cls=2, fy=FY, phi=PHI):
    return phi * (s['Zx'] if cls <= 2 else s['Sx']) * fy


def Mry(s, cls=2, fy=FY, phi=PHI):
    return phi * (s['Zy'] if cls <= 2 else s['Sy']) * fy


def Vr_w(s, fy=FY, phi=PHI):
    hw = (s['d'] - 2 * s['t']) / s['w']
    Fs = 0.66 * fy if hw <= 1014 / math.sqrt(fy) else 670 * math.sqrt(fy) / hw
    return phi * s['d'] * s['w'] * Fs


# ---------- beam-columns (13.8, 13.9) ----------
def U1(kappa, Cf, Ce, transverse=False):
    w1 = 1.0 if transverse else max(0.4, 0.6 - 0.4 * kappa)
    return max(1.0, w1 / (1 - Cf / Ce)) if Cf < Ce else 99.0


def beam_column(s, Cf, Mx, My, L, braced, kx=0.0, ky=0.0, cls=None, extra_x=0.0, Lb=None, KLx=None, KLy=None,
                transverse=False):
    """Interaction ratio per 13.8 (compression, Cf > 0) or 13.9 (tension, Cf < 0).
    Mx, My: max end moments (strong, weak) incl. sway effects; kx, ky: moment ratios (+ double curvature).
    braced: frame braced in the plane of bending (U1 from 13.8.5) else U1 = 1.0 (cases b, c).
    extra_x: additional strong-axis moment applied in single curvature (27.5.5.3(b)).
    Returns (ratio, detail)."""
    KLx = KLx or L; KLy = KLy or L; Lb = Lb or L
    c = cls or w_class(s, max(Cf, 0.0))
    if Mx < 1e-6 and extra_x <= 0:
        kx = 0.0
    if extra_x > 0:      # 0.2ZFy in single curvature combined with computed moments
        Mx = Mx + extra_x; kx = -1.0
    if Cf <= 0:          # 13.9
        Tr = PHI * s['A'] * FY; T = -Cf
        Mrx_ = Mrx(s, Lb, omega2_linear(kx), c); Mry_ = Mry(s, c)
        r1 = T / Tr + Mx / Mrx_inplane(s, c) + My / Mry_
        r2 = Mx / Mrx_ + My / Mry_ - (T * (s['Zx'] if c <= 2 else s['Sx']) / (Mrx_ * s['A']))
        return max(r1, r2), dict(case='tension', cls=c)
    a, b_ = (0.85, None) if c <= 2 else (1.0, 1.0)
    lam_y = KLy / s['ry'] * math.sqrt(FY / (math.pi ** 2 * E))
    beta = min(0.85, 0.6 + 0.4 * lam_y) if c <= 2 else 1.0
    Cex = math.pi ** 2 * E * s['Ix'] / L ** 2; Cey = math.pi ** 2 * E * s['Iy'] / L ** 2
    u1x = U1(kx, Cf, Cex, transverse) if braced else 1.0
    u1y = U1(ky, Cf, Cey, transverse) if braced else 1.0
    out = {}
    # (a) cross-section strength, braced frames only
    if braced:
        Cr0 = PHI * s['A'] * FY
        ba = 0.6 if c <= 2 else 1.0
        out['a'] = Cf / Cr0 + a * max(1.0, u1x) * Mx / Mrx_inplane(s, c) + ba * max(1.0, u1y) * My / Mry(s, c)
    # (b) overall member strength
    Crb = Cr_w(s, KLx, KLy)
    out['b'] = Cf / Crb + a * u1x * Mx / Mrx_inplane(s, c) + beta * u1y * My / Mry(s, c)
    # (c) lateral-torsional buckling
    Mrx_l = Mrx(s, Lb, omega2_linear(kx), c)
    out['c'] = Cf / Crb + a * (max(1.0, u1x) if braced else 1.0) * Mx / Mrx_l + beta * u1y * My / Mry(s, c)
    # (d) moments only
    out['d'] = Mx / Mrx_l + My / Mry(s, c)
    k = max(out, key=out.get)
    return out[k], dict(case=k, cls=c, Cr=round(Crb / 1e3), U1x=round(u1x, 2))


# ---------- HSS braces ----------
def hss_brace_limits(s, KL, sc4):
    """27.5.3.2 / 27.5.3.3 (via 27.6): returns list of failed limits."""
    f = []
    kl_r = KL / s['r']
    if kl_r > 200: f.append('KL/r > 200')
    if sc4 and kl_r < 70: f.append('KL/r < 70 (SC4 HSS)')
    lo, hi = 330 / SQ, 420 / SQ
    lim = lo if kl_r <= 100 else hi if kl_r >= 200 else lo + (hi - lo) * (kl_r - 100) / 100
    if s['bt'] > lim: f.append('b/t %.1f > %.1f' % (s['bt'], lim))
    return f
