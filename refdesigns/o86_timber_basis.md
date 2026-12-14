# Timber braced frame — design basis (CSA O86:24 incl. Update No. 2, Aug 2026; NBC 2020)

Design provisions to be implemented in the refdesigns pipeline for the mass timber
braced frame, with clause references. Summarised from the standard (English edition,
CSA OnDemand, read 2026-12-14); check against the standard before relying on a value.

## System and code limits
- No braced-frame clause in O86:24; the frame is designed by member (Cl. 7) and
  connection (Cl. 12) provisions.
- NBC 2020 Table 4.1.8.9, timber "braced or moment-resisting frames with ductile
  connections": MD Rd 2.0 Ro 1.5, LD Rd 1.5 Ro 1.5; height NL in SC1–SC2, 20 m (MD) /
  15 m (LD) in SC3–SC4. Other timber SFRS: Rd = Ro = 1.0, 15 m, NP in SC3–SC4.
  -> 11 storeys (41.9 m) is possible in Winnipeg (SC1) only; no Vancouver version.
- NBC 2020 encapsulated mass timber construction: <= 12 storeys and <= 42 m
  -> 11 storeys at 3.81 m.
- Finding on Masoud's T2: CLT platform-type shear walls are limited to 30 m even in
  SC1 (MD and LD, Table 4.1.8.9); his T2 is 41.9 m.

## Materials (Cl. 7.2, Table 7.1; Table 7.2, MPa; standard term, dry service)
| grade (D.Fir-L) | use | f_b (+/-) | f_v | f_c | f_cb | f_cp | f_tn | f_tg | E |
|---|---|---|---|---|---|---|---|---|---|
| 16c-E | columns (C3 297x298), compression braces | 14.0 / 14.0 | 2.0 | 30.2 | 30.2 | 7.0 | 20.4 | 15.3 | 12 400 |
| 18t-E | tension braces | 24.3 / 24.3 | 2.0 | 30.2 | 30.2 | 7.0 | 23.0 | 17.9 | 13 800 |
| 24f-E | girders, beams | 30.6 / 23.0 | 2.0 | 30.2* | 30.2* | 7.0 | 20.4* | 15.3* | 12 800 |
(* not recommended for that use.) Relative density G = 0.49 (Table A.12).

## Modification factors
- K_D (5.3.2, Table 5.1): 1.15 short term (wind, earthquake), 1.00 standard (live,
  snow), 0.65 long term (dead only). Where the long-term load P_L exceeds the
  standard-term load P_S: K_D = 1.0 - 0.50 log10(P_L/P_S) >= 0.65.
- K_S = 1.0 (dry service, Table 7.3); K_T = 1.0 (untreated, 7.4.3);
  K_H = 1.0 for single members (columns, braces, girders); 1.10 only for systems of
  >= 3 members at <= 610 mm (7.4.4).

## Members (Cl. 7.5)
- Compression parallel to grain (7.5.8): P_r = phi F_c A K_Zcg K_C, phi = 0.8,
  F_c = f_c (K_D K_H K_Sc K_T), K_Zcg = 0.68 Z^-0.13 <= 1.0 (Z = member volume, m^3),
  K_C = [1 + F_c K_Zcg C_c^3 / (35 E_05 K_SE K_T)]^-1, E_05 = 0.87 E,
  C_c = L_e / (face dimension) for each axis, larger governs, C_c <= 50.
- Tension parallel to grain (7.5.11): T_r = lesser of phi F_tn A_n and phi F_tg A_g,
  phi = 0.9, F_t = f_t (K_D K_H K_St K_T). Net-section holes <= 25 % of gross (12.4.4.6.2).
- Bending (7.5.6.6.1): M_r = phi F_b S K_X K_Zbg (K_L = 1, laterally supported by the
  floor, 7.5.6.3), phi = 0.9, F_b = f_b (K_D K_H K_Sb K_T), K_X = 1 (straight),
  K_Zbg = (130/b)^0.1 (610/d)^0.1 (9100/L)^0.1 <= 1.3 (L between points of zero moment).
- Shear (7.5.7.3): beams W_r = phi F_v 0.48 A_g C_V Z^-0.18 >= W_f; for beams < 2.0 m^3
  alternatively V_r = phi F_v 2A_g/3; phi = 0.9.
- Bearing (7.5.9.2): Q_r = phi F_cp A_b K_B K_Zcp, phi = 0.8.
- Combined (7.5.12): compression (P_f/P_r)^2 + (M_f/M_r) / (1 - P_f/P_E) <= 1 with P_r from
  f_cb; tension T_f/T_r + M_f/M_r <= 1; P_E = pi^2 E_05 K_SE K_T I / L_e^2.

## Brace connections: bolts / dowels with steel knife plates (Cl. 12.4)
- Requirements (12.4.4.2): N_f <= N_r (ductile yield) and P_f <= P_r = least of row shear,
  group tear-out and net tension (brittle); perpendicular loading also splitting.
- Yield (12.4.4.3.1): N_r = phi_y n_u n_s n_F, phi_y = 0.8; n_u = least of the Table 12.17A
  yield modes (single shear a, b, d, e, f, g; double shear a, c, d, g), with
  M_y = d_F^3 f_y / 6.
- Wood embedment (12.4.4.3.3.1): f_P = 50 G (1 - 0.01 d_F) J_X, f_Q = 22 G (1 - 0.01 d_F),
  angle by Hankinson, times (K_D K_SF K_T); J_X = 1.0 (non-CLT).
- Steel plate embedment (12.4.4.3.3.2): f = 3.0 (phi_steel / phi_y) F_u, phi_steel = 0.8,
  F_u = 450 MPa (G40.21 350W).
- Dowel yield (12.4.4.3.3.3): A307 / J429 Gr 2: 310 MPa; others (f_ym + f_um)/2.
- Row shear (12.4.4.4): PR_ri = phi_w PR_ij,min n_R, phi_w = 0.7,
  PR_ij = 1.2 f_v (K_D K_Sv K_T) K_LS t n_c a_cr, f_v from Table 7.2,
  K_LS = 0.65 side member / 1.0 internal member, a_cr = min(a_L, S_P).
- Group tear-out (12.4.4.5): PG_ri = phi_w [ (PR_i1 + PR_inR)/2 + f_t (K_D K_St K_T) A_PGi ],
  f_t = Table 7.2 net-section value.
- Net tension (12.4.4.6): per 7.5.11.
- Placement, load parallel to grain (12.4.3.1, Table 12.15): S_P >= 4 d_F, S_Q >= 3 d_F,
  loaded end a_L >= max(5 d_F, 50 mm), unloaded end a >= max(4 d_F, 50 mm),
  edge e_P >= max(1.5 d_F, S_Q/2). Single knife plate: outer rows <= 125 mm apart (12.4.3.4).

## Not yet read
- Annex B (fire resistance of large cross-section members, p. 441+): not needed for
  sizing, since the specimen's fire behaviour comes from the hybrid fire model.
- Clause 11.8 general seismic provisions: not needed in SC1.
