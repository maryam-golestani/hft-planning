# HFT test matrix: all options

Masoud's cases are marked (Masoud). Utilizations at/during fire = P0/Cu and Fmax/Cu; Cu (no φ) = 3484 kN for W310×97, 1600 kN for our glulam (3.5 m storey), 1542 kN for Masoud's glulam (3.81 m storey).

## Matched brace / moment-frame pairs

| Pair | Moment frame | Braced frame | K_NS/K_PS | Utilization in design | Start of fire P0/Cu | Max in fire Fmax/Cu | End of run |
|---|---|---|---|---|---|---|---|
| Low restraint | MFP_66 (perimeter MRFs) | M_S01_6 (perimeter braces, 6 storeys) | 0.023 / 0.013 | 0.79 / 0.53 | 0.32 / 0.32 | 0.42 at 77 / 0.38 at 80 | 115 / 105 min |
| Higher restraint | MFC_66 (central MRFs through C3) | M_S1W_6 (chevrons beside C3, 6 storeys) | 0.170 / 0.381 | 0.81 / 0.49 | 0.28 / 0.30 | 0.71 at 61 / 0.86 at 41 | > 180 / > 180 min |

## All options

| Case | Site | Scenario | Storeys | Gypsum | KNS/KPS (stiffness ratio) | C3 utilization in design (worst) | Load combination that governs | Utilization at start of fire test, P₀/Cu | Max utilization during fire test, Fmax/Cu (at min) | P₀ (kN) | End of run | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Steel moment frames, 6 storeys, 1 layer (C3 W310×97)** | | | | | | | | | | | | |
| **S2** (Masoud) | Wpg | his 6-storey moment frame, all gridlines moment-connected | 6 | 1 | 0.108 | 0.66 | 1.25D+1.4W+0.5L | 0.31 | 0.64 at 67 | 1,075 | 164 min | his η is a gravity-level check; our full check with dynamic wind gives 0.995 (M_S2) |
| **S2E** (Masoud) | Van | his Type LD MRF for Vancouver seismic, C3 gridlines outside the SFRS | 6 | 1 | 0.255 | 0.63 | 1.0D+0.5L+0.25S+1.0E | 0.28 | 0.78 at 49 | 975 | > 180 min | his design, not rechecked |
| MFP_66 | Wpg | perimeter MRFs, interior on shear tabs, 6 m bays | 6 | 1 | 0.023 | 0.79 | 1.25D+1.4W+0.5L | 0.32 | 0.42 at 77 | 1,111 | 115 min | meets NBC 2020 / S16-24 |
| MFP_65 | Wpg | perimeter MRFs, 6-5-5-6 m bays | 6 | 1 | 0.036 | 0.71 | 1.25D+1.4W+0.5L | 0.22 | 0.39 at 80 | 778 | > 180 min | meets NBC 2020 / S16-24 |
| MF6_WPG | Wpg | all gridlines moment-connected (= Masoud’s S2, redesigned), 6 m | 6 | 1 | 0.113 | 0.95 | 1.25D+1.4W+0.5L | 0.31 | 0.65 at 66 | 1,078 | 176 min | meets NBC 2020 / S16-24 |
| MFU_65 | Wpg | all gridlines, 6-5-5-6 m | 6 | 1 | 0.158 | 0.93 | 1.25D+1.4W+0.5L | 0.22 | 0.67 at 64 | 782 | > 180 min | meets NBC 2020 / S16-24 |
| MW3_107 | Wpg | middle 3 gridlines as MRFs; C3 designed W310×107, 0.92 as W310×97 | 6 | 1 | 0.133 | 0.66 | 1.25D+1.4W+0.5L | 0.31 | 0.68 at 64 | 1,065 | > 180 min | meets NBC 2020 / S16-24 |
| MW1_107 | Wpg | middle gridline only as MRF; C3 designed W310×107, 0.79 as W310×97 | 6 | 1 | 0.166 | 0.58 | 1.25D+1.4W+0.5L | 0.28 | 0.70 at 61 | 988 | > 180 min | meets NBC 2020 / S16-24 |
| MFC_66 | Wpg | central MRFs through C3, perimeter on shear tabs, 6 m | 6 | 1 | 0.170 | 0.81 | 1.25D+1.4W+0.5L | 0.28 | 0.71 at 61 | 978 | > 180 min | meets NBC 2020 / S16-24 |
| MFC_65 | Wpg | central MRFs through C3, 6-5-5-6 m | 6 | 1 | 0.242 | 0.71 | 1.25D+1.4W+0.5L | 0.19 | 0.73 at 59 | 654 | > 180 min | meets NBC 2020 / S16-24 |
| MFV_107 | Van | all 5 gridlines Type MD MRF; C3 designed W310×107, 1.00 as W310×97 (middle-3 not feasible) | 6 | 1 | 0.135 | 0.96 | S16 27.2.3.2 column stability (both axes) (capacity design) | 0.31 | 0.68 at 63 | 1,077 | > 180 min | meets NBC 2020 / S16-24 |
| **Braced steel, 2 layers — low restraint (bracing away from C3)** | | | | | | | | | | | | |
| **S0** (Masoud) | Wpg | his standard furnace test of the S0/S1 load (no restraint) | 12 | 2 | 0.000 | 1.02 | 1.25D+1.5L+1.0S | 0.61 | 0.61 at 0 (standard test) | 2,120 | 161 min | standard test (β = 0) |
| **S1** (Masoud) | Wpg | his 12-storey braced building, perimeter chevrons only | 12 | 2 | 0.023 | 1.02 | 1.25D+1.5L+1.0S | 0.61 | 0.68 at 129 | 2,120 | 162 min | C3 over capacity (1.02) — 10 storeys fixes it (M_S01_10) |
| **W1** (Masoud) | Wpg | his physical braced hybrid test: tension-only X braces in the gridline-C end bays | 12 | 2 | 0.023 | 1.01 | 1.25D+1.5L+1.0S | 0.60 | 0.68 at 129 | 2,102 | 162 min | C3 over capacity (1.01) |
| M_S01 | Wpg | Masoud’s S0/S1: perimeter bracing only, 12 storeys | 12 | 2 | 0.023 | 1.04 | 1.25D+1.5L+0.4W | 0.64 | 0.71 at 123 | 2,238 | 158 min | C3 over capacity (1.04) |
| M_S01_10 | Wpg | same, 10 storeys | 10 | 2 | 0.020 | 0.87 | 1.25D+1.5L+1.0S | 0.54 | 0.61 at 141 | 1,869 | 170 min | matches S1W load ratio |
| M_S01_6 | Wpg | perimeter bracing only, 6 storeys (braced twin of MFP_66, same plan) | 6 | 1 | 0.013 | 0.53 | 1.25D+1.5L+1.0S | 0.32 | 0.38 at 80 | 1,112 | 105 min | meets NBC 2020 / S16-24; pairs with MFP_66 |
| M_S01_65 | Wpg | same, 12 storeys, 6-5-5-6 m bays | 12 | 2 | 0.033 | 0.74 | 1.25D+1.5L+0.4W | 0.46 | 0.58 at 145 | 1,593 | > 180 min | meets NBC 2020 / S16-24 |
| M_W1 | Wpg | X braces in the gridline-C end bays, tension-only, 12 st | 12 | 2 | 0.024 | 1.03 | 1.25D+1.5L+0.4W | 0.62 | 0.69 at 126 | 2,174 | 160 min | C3 over capacity (1.03) |
| M_S01E | Van | perimeter bracing only, Type LD CBF, 12 st | 12 | 2 | 0.023 | 1.02 | 1.25D+1.5L+1.0S | 0.64 | 0.71 at 123 | 2,237 | 158 min | C3 over capacity (1.02); W360 jumbo brace columns |
| **Braced steel, 2 layers — high restraint (bracing at C3)** | | | | | | | | | | | | |
| **S1W** (Masoud) | Wpg | his chevrons beside C3 (wind) | 12 | 2 | 0.389 | 0.85 | 1.25D+1.5L+1.0S | 0.50 | 0.96 at 35 | 1,757 | > 180 min | dropped by him as a duplicate; meets code (our M_S1W) |
| **S1V** (Masoud) | Wpg | his V braces into C3’s top | 12 | 2 | 0.698 | 0.66 | 1.25D+1.5L+1.0S | 0.39 | 0.99 at 33 | 1,367 | > 180 min | dropped by him as a duplicate; meets code (our M_S1V) |
| **W2** (Masoud) | Wpg | his tension-only diagonals into C3’s top | 12 | 2 | 0.229 | 1.02 | 1.25D+1.5L+1.0S | 0.61 | 0.93 at 77 | 2,120 | > 180 min | C3 over capacity (1.02) |
| **S1E** (Masoud) | Van | his chevrons beside C3, Type LD CBF (Vancouver) | 12 | 2 | 0.667 | 0.60 | 1.25D+1.5L+1.0S | 0.36 | 0.98 at 72 | 1,253 | > 180 min | capacity design on C3 only; C3 Class 3 in a braced bay |
| **E1** (Masoud) | Van | his diagonals into C3’s top, Type LD CBF (Vancouver) | 12 | 2 | 0.593 | 0.49 | 1.25D+1.5L+1.0S | 0.29 | 0.93 at 37 | 1,006 | > 180 min | dropped by him as a duplicate |
| **E2** (Masoud) | Van | his Type D EBF, links beside C3 (Vancouver) | 12 | 2 | 0.472 | 0.58 | 1.0D+0.5L+0.25S+1.0E | 0.26 | 0.89 at 83 | 922 | > 180 min | his design, not rechecked |
| M_S1W | Wpg | chevrons beside C3 (Masoud’s S1W), 12 st | 12 | 2 | 0.440 | 0.84 | 1.25D+1.5L+0.4W | 0.52 | 0.98 at 72 | 1,807 | > 180 min | meets NBC 2020 / S16-24 |
| M_S1W_65 | Wpg | chevrons beside C3, 6-5-5-6 m bays | 12 | 2 | 0.700 | 0.67 | 1.25D+1.5L+0.4W | 0.41 | 1.00 at 69 | 1,435 | > 180 min | meets NBC 2020 / S16-24 |
| M_S1W_6 | Wpg | chevrons beside C3, 6 storeys (braced twin of MFC_66 / MW1_107) | 6 | 1 | 0.381 | 0.49 | 1.25D+1.5L+1.0S | 0.30 | 0.86 at 41 | 1,033 | > 180 min | meets NBC 2020 / S16-24; load matches MFC_66, stiffness ratio about 2× |
| M_S1W_14 | Wpg | chevrons beside C3, 14 st | 14 | 2 | 0.838 | 0.75 | 1.25D+1.5L+0.4W | 0.47 | 1.05 at 65 | 1,640 | > 180 min | more storeys lowers C3’s share |
| M_S1V | Wpg | V braces into C3’s top (Masoud’s S1V) | 12 | 2 | 0.675 | 0.70 | 1.25D+1.5L+0.4W | 0.42 | 1.00 at 69 | 1,479 | > 180 min | meets NBC 2020 / S16-24 |
| M_S1V_BF | Wpg | same building as M_S1V; the two storey-1 V braces framing into C3’s top are in the fire too (board-protected like C3, 2 layers) | 12 | 2 | 0.675 → 0.267 after the braces buckle | 0.70 | 1.25D+1.5L+0.4W | 0.42 | 0.83 at 116 | 1,461 | > 180 min | heated braces lift the floor and unload C3 to 1,215 kN, buckle at about 60–70 min (brace steel ≈ 200 °C) and hand their load back: C3 jumps +60% in 10 min |
| M_S1V_BFu | Wpg | same, braces unprotected (sensitivity) | 12 | 2 | 0.675 → 0.267 after the braces buckle | 0.70 | 1.25D+1.5L+0.4W | 0.42 | 0.91 at 79 | 1,461 | 157 min | braces reach 470 °C in 10 min: C3 drops to 0.12 Cu, then the braces buckle and C3 takes 0.67 Cu by 30 min while still at 100 °C; C3 fails at 157 min |
| M_E1W | Wpg | diagonals into C3’s top, tension–compression (wind twin of E1) | 12 | 2 | 0.382 | 0.70 | 1.25D+1.5L+0.4W | 0.43 | 0.92 at 79 | 1,486 | > 180 min | meets NBC 2020 / S16-24 |
| M_E2W | Wpg | EBF geometry beside C3, links elastic (wind twin of E2) | 12 | 2 | 0.367 | 0.69 | 1.25D+1.4W+0.5L | 0.38 | 0.89 at 82 | 1,327 | > 180 min | meets NBC 2020 / S16-24 |
| M_W2 | Wpg | diagonals into C3’s top, tension-only | 12 | 2 | 0.377 | 1.24 | 1.25D+1.4W+0.5L | 0.48 | 0.94 at 76 | 1,688 | > 180 min | C3 fails (1.24): not an option |
| M_S1E | Van | chevrons beside C3, Type LD CBF (Masoud’s S1E) | 12 | 2 | 0.659 | 0.52 | S16 27.5.5 capacity Cprob (capacity design) | 0.25 | 0.93 at 77 | 859 | > 180 min | C3 Class 3 in braced bay (assumption) |
| M_S1VE | Van | V braces into C3’s top, Type LD CBF (seismic twin of S1V) | 12 | 2 | 0.856 | 0.48 | S16 27.5.5 capacity Cprob (capacity design) | 0.20 | 0.96 at 74 | 710 | > 180 min | C3 Class 3 in braced bay (assumption) |
| M_E1 | Van | diagonals into C3’s top, Type LD CBF | 12 | 2 | 0.601 | 0.48 | S16 27.5.5 capacity Cprob (capacity design) | 0.21 | 0.91 at 80 | 736 | > 180 min | C3 Class 3 in braced bay (assumption) |
| M_E2 | Van | Type D EBF, links beside C3 | 12 | 2 | 0.619 | 0.97 | S16 27.7.16 column, alpha 2.46, (capacity design) | 0.25 | 0.93 at 78 | 883 | > 180 min | C3 at 0.98 (27.7.16) |
| **Mass timber, office, C3 = glulam 297×298 on the main floor (Masoud’s CLT-wall buildings; our glulam braced frames)** | | | | | | | | | | | | |
| **T0** (Masoud) | Wpg | his standard furnace test, glulam 4-storey (no restraint) | 4 | 1 | 0.000 | 0.99 | 1.25D+1.5L+1.0S | 0.40 | 0.40 at 0 (standard test) | 616 | 113 min | standard test (β = 0) |
| **T1** (Masoud) | Wpg | his 4-storey glulam girders + CLT + topping, CLT shear walls, 6 m bays | 4 | 1 | 0.032 | 0.99 | 1.25D+1.5L+1.0S | 0.40 | 0.40 at 0 (no expansion; sheds load) | 616 | 118 min | his design, not rechecked (η 0.99) |
| **T2** (Masoud) | Wpg | his 11-storey point-supported CLT, 3 × 4 m grid, CLT shear walls | 11 | 1 | 0.144 | 0.96 | 1.25D+1.5L+1.0S | 0.38 | 0.38 at 0 (no expansion; sheds load) | 582 | 137 min | CLT shear walls limited to 30 m (NBC 2020 Table 4.1.8.9); T2 is 41.9 m |
| TA4_P | Wpg | 4 × 4 bays of 6 m (steel-frame geometry), chevrons in the middle half of each facade; C3 = Masoud’s glulam 297×298 (KPS 260 kN/mm); 4 × 3.5 m | 4 | EMTC | 0.001 | 0.87 | 1.4D (KD 0.65, long-term) | 0.41 | 0.41 at 0 (no expansion; sheds load) | 653 | 110 min (residual section buckles) | Winnipeg (SC1); ductile dowel connections, up to 9 dowels per brace end |
| TA4_C | Wpg | same + chevrons in the two bays beside C3 (timber twin of steel S1W); C3 = Masoud’s glulam 297×298 (KPS 260 kN/mm); 4 × 3.5 m | 4 | EMTC | 0.590 | 0.71 | 1.4D (KD 0.65, long-term) | 0.37 | 0.37 at 0 (no expansion; sheds load) | 590 | > 180 min; F < 50% P₀ at 109 | Winnipeg (SC1); ductile dowel connections, up to 11 dowels per brace end |
| TB8_3200_P | Wpg | 8 × 8 bays of 3.2 m (25.6 m plan), chevrons in the middle half of each facade; C3 = Masoud’s glulam 297×298 (KPS 260 kN/mm); 12 × 3.5 m | 12 | EMTC | 0.008 | 0.80 | 1.4D (KD 0.65, long-term) | 0.39 | 0.39 at 0 (no expansion; sheds load) | 623 | 114 min (residual section buckles) | Winnipeg (SC1); ductile dowel connections, up to 28 dowels per brace end; 42 m = NBC 2020 EMTC limit; dynamic wind Cg 2.08 |
| TB8_3200_C | Wpg | same + chevrons in the two bays beside C3; C3 = Masoud’s glulam 297×298 (KPS 260 kN/mm); 12 × 3.5 m | 12 | EMTC | 1.076 | 0.41 | 1.4D (KD 0.65, long-term) | 0.28 | 0.28 at 0 (no expansion; sheds load) | 445 | > 180 min; F < 50% P₀ at 96 | Winnipeg (SC1); ductile dowel connections, up to 28 dowels per brace end; 42 m = NBC 2020 EMTC limit; dynamic wind Cg 2.08 |
| TB8_3600_C | Wpg | 8 × 8 bays of 3.6 m (28.8 m plan), chevrons in the middle half of each facade + the two bays beside C3 (load matched to TB8_3200_P); C3 = Masoud’s glulam 297×298 (KPS 260 kN/mm); 12 × 3.5 m | 12 | EMTC | 1.057 | 0.68 | 1.4D (KD 0.65, long-term) | 0.36 | 0.36 at 0 (no expansion; sheds load) | 572 | > 180 min; F < 50% P₀ at 97 | Winnipeg (SC1); ductile dowel connections, up to 26 dowels per brace end; 42 m = NBC 2020 EMTC limit; dynamic wind Cg 2.05 |
