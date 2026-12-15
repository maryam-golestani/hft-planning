# MFC_66_7 — design summary and specifications

Steel moment-frame building, Winnipeg, office. Our design (based on Masoud's S2 building: the same plan and loads, with 7 storeys and moment frames on the two gridlines through C3 only).
Designed to NBC 2020 and CSA S16-24 by `refdesigns/designs.py`, run 2026-12-14. Results: `out/design_MFC_66_7.json`, `out/designs.json['MFC_66_7']`.
Design-criteria grade **A**: all members ≤ 1.0, drift and acceleration within limits, design converged.

## 1. Building

| Item | Value |
|---|---|
| Plan | 4 × 4 bays of 6.0 m = 24.0 m × 24.0 m |
| Storeys | 7 × 3.81 m = 26.7 m |
| Occupancy | Office (NBC Part 4, live load 2.4 kPa with NBC 4.1.5.9 tributary-area reduction) |
| Site | Winnipeg (q50 = 0.45 kPa, snow 1.72 kPa roof, Sa(0.2) = 0.054) |
| Lateral system | Moment-resisting frames on gridline 2 in X and gridline 2 in Y only, i.e. the two frames that cross at C3. All other beam-to-column connections are shear tabs (gravity framing). |
| Seismic system classification | Type MD MRF (Rd = 3.5, Ro = 1.5). Winnipeg is SC0, so S16 Clause 27 seismic detailing does not apply; wind governs. |
| Floor | Composite steel deck + concrete slab (Masoud's S2 loads) |
| Fire protection on C3 | 1 layer 15.9 mm Type X gypsum board (test configuration) |

**Loads** (Masoud's S2 values, kPa): dead 4.65 per floor, 4.15 at the roof; live 2.4 (office); snow 1.72 on the roof.

## 2. C3 — the test column

| Item | Value |
|---|---|
| Position | Grid (2, 2), the centre column, ground storey |
| Section | W310×97, G40.21 350W (Fy = 350 MPa) |
| Properties | A = 12 300 mm², d = 308 mm, b = 305 mm, Ix = 222×10⁶ mm⁴, Iy = 72.4×10⁶ mm⁴, rx = 134 mm, ry = 76.9 mm, Zx = 1.59×10⁶ mm³, Zy = 0.723×10⁶ mm³ |
| Section class | Class 3 (flange). Acceptable here: no seismic ductility requirement in Winnipeg (SC0). |
| Length | 3.81 m storey (3.759 m test length in the hybrid fire model) |
| Factored compressive resistance | Cr = 3 135 kN (φ = 0.9, weak-axis buckling, KL = 3.81 m) |
| Unfactored buckling resistance | Cu = 3 484 kN (no φ), used for the fire utilizations |
| Axial stiffness | K_PS = EA/L = 654.4 kN/mm |
| Column above (storey 2) | W310×179; storeys 3–4 W310×500, 5–6 W310×342, 7 W310×313 |
| Connections to C3 | Moment connections in both X and Y (C3 is in both frames). One of the two directions is a weak-axis (web) moment connection; this needs a specific detail (e.g. stiffener/tee into the web). |

**C3 design check (CSA S16-24 Clause 13.8, beam-column):**

| Load combination | C3 axial force (kN) | Ratio |
|---|---|---|
| **1.25D + 1.4W + 0.5L, wind +Y (governs)** | **1 316**, with My = 57.3 kN·m and U2 = 1.10 | **0.80** |
| 1.25D + 1.5L + 1.0S (gravity only) | 1 585 | 0.51 |
| 1.4D | 1 352 | 0.43 |
| D + L | 1 184 | 0.38 |

Live-load reduction factor on C3: 0.513. Gravity alone is half the capacity. Wind bending from the moment frames (weak-axis moment, amplified by U2 = 1.10) brings it to 0.80.

## 3. Members

**Columns.** W310 sections; the same section over two storeys where possible.

| Column position | Storeys 1–2 | Storeys 3–4 | Storeys 5–6 | Storey 7 |
|---|---|---|---|---|
| Corners | W310×375 | W310×313 | W310×313 | W310×313 |
| Edge columns | W310×500 | W310×454 | W310×313 | W310×313 |
| Interior columns (except C3) | W310×500 | W310×500 | W310×342 | W310×313 |
| C3 line (grid 2,2) | W310×97 (storey 1, specimen) / W310×179 (storey 2) | W310×500 | W310×342 | W310×313 |

Highest column ratio (excluding C3): 0.51 (W310×179 above C3, wind +Y). The column sizes are driven by the drift limit, not strength (see section 4).

**Beams:**

| Member | Section | Highest ratio |
|---|---|---|
| Moment-frame girders, gridline 2 X and Y, all storeys | W360×110 | 0.63 (wind −Y) |
| Gravity girders, storeys 1–2 | W410×74 | — |
| Gravity girders, storeys 3–6 | W410×60 | — |
| Gravity girders, roof | W360×39 | 0.95 (1.25D + 1.5S + 0.4W) |
| Infill beams | W310×33 | 0.84 (1.25D + 1.5L + 0.4W) |

## 4. Global checks

**Wind** (NBC 2020 4.1.7, Dynamic Procedure: f0 < 1 Hz, so the building is dynamically sensitive; not "very sensitive"):

| Direction | Natural frequency | Gust factor Cg | Drift (limit h/500) | Peak acceleration (office limit 2.5 % g) |
|---|---|---|---|---|
| X | 0.68 Hz (T = 1.46 s) | 2.28 | h/828 | 1.54 % g |
| Y | 0.56 Hz (T = 1.79 s) | 2.40 | **h/517** (governs the column sizes) | 1.87 % g |

- **Wind load cases:** NBC cases A–D.
- **Wind combinations:** 1.25D + 1.4W + 0.5L and 0.9D + 1.4W; wind also as a companion load with 0.4W.
- **P-Δ:** U2 is at most 1.13 (wind).

**Seismic** (NBC 2020 4.1.8.11, ESFP):

| Item | Value |
|---|---|
| Building weight | W = 19 375 kN |
| Base shear | V = 47 kN (0.24 % W), Rd·Ro = 5.25 |
| Inter-storey drift | ≤ 0.1 % |
| P-Δ | U2 = 1.08 |

Seismic doesn't govern.

**Design iterations:** 12 iterations. The Y-direction wind drift (initially 2.9× the limit) drove the column upsizing. Final: no failures.

## 5. Hybrid fire test parameters

| Item | Value |
|---|---|
| Substructure stiffness at C3's top | K_NS = 136.3 kN/mm |
| Stiffness ratio K_NS / K_PS | **0.208** |
| Load at the start of the fire (D + 0.25L + 0.25S) | P0 = 1 085 kN → P0/Cu = **0.31** |
| Fire model | EN 1993-1-2 steel heating, ISO 834 fire, 1 layer 15.9 mm Type X on C3, linear K_NS spring |
| Peak C3 force | 2 641 kN at 54 min (C3 steel 380 °C) → Fmax/Cu = **0.76** |
| C3 force below 50 % of P0 | at 142 min |
| End of run | no failure in 180 min |

C3 force history (kN): 1 082 at 0 min · 1 504 at 15 · 1 851 at 30 · 2 580 at 45 · **2 641 at 54** · 2 633 at 60 · 2 332 at 75 · 1 620 at 90 · 681 at 120 · 487 at 150 · 258 at 180.

## 6. Notes and open items

- **Detailing:** C3 is in both moment frames, so it needs one strong-axis and one weak-axis moment connection at the first floor. The weak-axis one is the less common detail and should be designed explicitly.
- **Heavy columns:** the W310×454–500 columns come from the Y-direction drift check (h/517 against h/500). The design pipeline upsizes column groups as a whole, so the gravity columns are heavier than strength needs. This doesn't change C3 or K_NS much, but the frame could be optimised (e.g. heavier frame girders, lighter gravity columns).
- **Not designed:** connections, base plates, foundations and the floor diaphragm.
- **Basis of comparison:** this is the "in-between" option between MF6_WPG (stiffness ratio 0.11, C3 0.95) and MFC_65 (0.24, 0.71).
