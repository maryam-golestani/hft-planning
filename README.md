# HFT Planning

Planning models for hybrid fire tests (HFT) of the ground-floor column C3: W310x97 steel and 297 x 298 glulam, Canadian basis (NBC 2020, CSA S16, CSA O86).

- `hfp-tool-draft.html`: interactive planning tool, with a 3D model, SAP2000-style 2D views, member checks, virtual hybrid fire tests, section thermal analysis comparison, braced-bay candidates and draft paper comparisons. Open it directly, or start `run_tool.bat` (`python serve.py`) to get the Run models and Export buttons.
- Building and fire models (OpenSeesPy): `model.py`, `ambient.py`, `sweep.py`, `fire.py`, `heat.py`, `braced_c3.py`, `travel.py` (travelling fire, paused).
- Code_Aster checks: `aster_export.py`, `aster_heat.py`, `run_aster_all.py`, `compare_aster.py`, `compare_heat.py`; input files in `aster/`.
- Results: `out/` (model output), `data/` (copies the tool reads, plus `hfp-data.js`); `make_datajs.py` rebuilds the bundle.
- `export.py`: report in Word, PDF and LaTeX, a Jupyter notebook, CSV/JSON data and figures, written to `exports/` (not tracked).

Fire exposure is the ISO 834 standard fire in every model; runs differ only in the section thermal analysis (EN simplified code method, or 2D heat transfer with heat.py, verified against Code_Aster).

Python 3.12 with openseespy and numpy; export.py also installs matplotlib, python-docx and reportlab on first use.

## Bracing on gridline C and lateral design (added 2026-12-03)

- `lateral.py`: NBC 2020 wind (q1/50 = 0.45 kPa, dynamic gust factor where fn < 1 Hz, Cases A/B/C, notional loads, U2, h/500)
  and, for the Vancouver cases, NBC 2020 seismic (equivalent static force, accidental torsion, drift, CSA S16 capacity design).
  Writes `out/lateral.json`, `out/lateral_loads.json` (storey forces used by `model.apply_loads`) and `out/braced_design.json`.
  `python lateral.py` then `python lateral.py --wind-only` (S2, T01, T2).
- New numerical cases (12-storey S01 geometry, C3 stays W310x97): W1 tension-only X braces in the end bays of gridline C,
  W2 tension-only diagonals from C3's top to the adjacent column bases (both Winnipeg wind), E1 the same diagonals as a
  Type LD CBF, E2 a ductile EBF with 1.0 m shear links beside C3 (both Vancouver seismic).
- Vancouver hazard: site class C values from Adams et al. (2019), 12CCEE, Table 2. Replace `SITES['Vancouver']['Sa']` in
  `lateral.py` with the NRCan NBC 2020 tool output for the site (XC) and rerun.
- S2 seismic: `python lateral.py --mf` checks S2 (Winnipeg, Rd 1.5 Ro 1.3) and designs S2E, the same 6-storey frame in Vancouver as a
  CSA S16 Type LD MRF (drift <= 2.5%, strong column / weak beam enforced in X, reported in Y; panel zones reported).
- Overview table: one row per case at the top of the tool and in the exports (`overview.csv`, `fig_overview.png`) with an
  elevation thumbnail, C3 factored load, fire load P0, ambient and fire utilization, K, beta, peak force and fire outcome.
- Run order: `lateral.py`, `lateral.py --wind-only`, `lateral.py --mf`, `ambient.py <keys>`, `braced_c3.py --heat=both`, `make_datajs.py`.
- Code_Aster is no longer used for new work (heat.py and OpenSees only).

## Case list (2026-12-04)
Ten scenarios. Physical: S0 (steel 12-st braced, standard test), W1 (steel 12-st braced, hybrid, tension-only X braces in the end bays),
S2 (steel 6-st moment frame, hybrid), T0/T1 (glulam 4-st, standard / hybrid), T2 (glulam 6-st point-supported CLT, hybrid).
Numerical: W2, S1E, E2, S2E. S1, S1W, S1V and E1 were dropped from the tool and exports as duplicates; their model code is kept.
Load combinations are shown by name (gravity, wind, seismic) instead of C1-C6 codes.

## Failure criteria, loads and naming (2026-12-04)
- fire.py runs continue past the EN 1363-1 limits to non-convergence or 180 min and record each criterion in `crit`: contraction > h/100,
  rate > 3h/1000 per min, loss of stability (specimen axial tangent stiffness <= 0, from the condensed system tangent minus the substructure),
  non-convergence, and F >= N_b,fi (EN 1993-1-2 4.2.3.2 / EN 1995-1-2 reduced section; stored per step as `Nb`). `fail` keeps its old meaning.
- Nonlinear springs: the applied load now starts the column exactly at P0 (uses the downward branch of the pushover backbone).
- Overview: governing ULS combination, C3 loads D / D+0.25L / D+0.5L / D+0.25S, Ts = peak - P0 and D+Ts combinations, failure time by criterion.
- The stiffness ratio is written K_NS/K_PS (not beta); K is K_NS.

## 1 h FRR check (2026-12-04)
`python frr_1h.py` runs S0 (W310x97) and T0 (glulam 297x298) as standard furnace tests: ISO 834 / CAN/ULC-S101, constant load, K = 0, one layer 15.9 mm Type X, at D+L, the S101 App. C test load Pr/alpha and the reference load, both section thermal analyses. Writes `out/frr_1h.json` (run `make_datajs.py` after). Result (heat.py): S0 75 min at D+L and Pr/alpha, T0 117 / 112 min. Code support: NBC App. D Table D-2.6.1.F (M/D = 79 >= 55 gives 1 h for steel); D-2.11 glulam 59.5·f min bare; O86 Annex B with the WDM 30 min credit for 15.9 mm Type X. Shown in the tool overview and the exports.

## T2 rebuilt at 11 storeys (2026-12-04)
M asked for T2 with C3 utilization close to 100% at about 12 storeys. 12 storeys gives eta = 1.10 (and 45.7 m, above the 42 m NBC 2020 EMTC height), so T2 is now 11 storeys (41.9 m): C3 1.25D+1.5L+1.0S = 945 kN, eta = 0.96, P0 = 582 kN, K_NS = 34.9 kN/mm. Lateral: 7-ply CLT shear walls on all four sides (2 x 18 m along X, 2 x 16 m along Y); wall-line columns replaced by CLT wall vertical strips (`wallv`), in-plane stiffness as equivalent diagonals (`WALL_T2_*`, assumed; C3 load and K_NS insensitive). NBC 2020 wind: V = 1291 kN each way, factored 50 / 57 kN/m of wall, chord 1211 kN compression / 600 kN tension per 3 m strip, SLS drift h/3434. `python lateral.py --wind-only` then `python ambient.py T2` then `python lateral.py --t2-walls`; fire with `python fire.py --heat=ht --only=T2` (merges into the existing file). Fire (reference load): no force rise, F < 50% P0 at 135 (EN) / 154 (heat.py) min, non-convergence 137 / 158-162 min. NBC 2020 EMTC would need 2 h columns (normally two layers of Type X); the test keeps one layer like the purchased specimens.

## Gravity and snow loads (documented 2026-12-04)
Office L = 2.4 kPa on all suspended floors (no corridor / first-storey 4.8 kPa zones); partitions 1.0 kPa as dead; no roof live load (snow governs); NBC 4.1.5.9 column live load reduction 0.3 + sqrt(9.8/B), C3: 0.457 (12-st steel), 0.533 (S2), 0.601 (T0/T1), 0.586 (T2). Snow Winnipeg for all cases: Ss 1.9, Sr 0.2, Cb 0.8 -> 1.72 kPa roof.

## Design assumptions tab (2026-12-04)
`python assumptions.py` writes `out/assumptions.json` (per-case table: location, storeys/grid, floor and lateral systems, sections, loads, wind, earthquake, C3 governing combination, K_NS; plus common sections: materials, itemized dead loads, live/snow, wind, seismic, combinations, fire, analysis assumptions). Run `make_datajs.py` after. Shown in the tool's "Design assumptions" tab and in the exports (two tables + text, `design_assumptions.csv`). PDF tables now wrap their cells.

## S2E review: CSA S16-24 Type LD MRF with C3 outside the SFRS (2026-12-04, branch maryam)
C3 (W310x97) is Class 3: flange b/2t = 305/(2 x 15.4) = 9.90 > 170/sqrt(350) = 9.09 (Class 2 limit; Class 3 limit 10.69). S16-24 27.4.2.1 asks LD MRF
columns to be Class 1, or Class 2 where the strong-column check of 27.4.2.2 applies, so the previous S2E (C3 joint SCWB 0.43, X SCWB min 0.94,
weak-axis Y SCWB 0.25 reported only, panel zone 7.8 at C3) did not comply. Changes (`python lateral.py --mf S2E`, `design_lmrf`):
- The two gridlines through C3 are not part of the SFRS. Their beam-to-column connections stay moment-resisting; the SFRS is designed on a model
  with those beam-end moments released (`model.build(..., sfrs_only=True)`, `model.MF_NONSFRS`), so it carries all of V.
- SFRS: X frames on the other 4 gridlines (strong-axis columns), Y frames on the other 4 (weak-axis columns). X girders and Y beams sized separately
  (`model.MFSEC_Y`, saved as `mfy` in `out/braced_design.json`): X W530x101 / W530x101 / W410x60, Y W460x74 / W460x74 / W410x60 (storeys 1-2 / 3-4 / 5-6).
- SCWB enforced at every SFRS joint in both directions (min 1.00 X, 1.07 Y); SFRS columns Class 1, or Class 2 below the top storey; beams Class 1.
  Drift 1.16 % / 1.81 % (SFRS model, RdRo x elastic, U2); panel zones up to 3.1 (doublers up to 46 mm total).
- Members on the C3 gridlines checked per 27.1.4: 1.0D+0.5L+0.25S plus the full-model forces scaled to RdRo x the SFRS-model drift; C3 with Class 3
  (elastic S) resistances (`model.c3_class3_util`, also used for the specimen in `ambient.py` now). C3 fails: eta 1.35 (X, strong axis) and 2.32
  (Y, weak axis, 301 kNm). It would need the storey-1 design drift to drop to about 0.45-0.5 %, so a stiffer SFRS (braces or walls) would be needed.
- Hazard: the repo's Adams et al. (2019) site class C values are used as the NBC 2020 Vancouver values (confirm with the NRCan tool).
Reruns: `python ambient.py S2E`, `python braced_c3.py --heat=en S2E` (now also runs the matched standard test, K = 0, same P0), `assumptions.py`, `make_datajs.py`.
Result (EN method, 1 layer 15.9 mm Type X, D+0.25L+0.25S): K_NS 124.2 kN/mm, K_NS/K_PS 0.190, P0 902 kN (eta_fire 0.29); hybrid peak 2499 kN at 60 min,
loss of stability 97 min (linear and nonlinear spring); standard test 112 min. Code_Aster not used.

## Two layers of Type X on C3 in the 12-storey steel buildings (2026-12-04)
M: S0 (and the S1 reference), W1, W2, S1E, E2 now have 2 x 15.9 mm Type X (31.8 mm); S2, S2E and glulam keep one layer. heat.py spec 'steel2' (heat.json key), EN method d_p = 31.8 mm with a 24 min moisture plateau; `fire.LAYERS12`, `steel_hybrid(..., layers=)`. Earliest failure (heat.py): S0 79 -> 138, W1 79 -> 138, W2 78 -> 136, S1E 83 -> 143, E2 87 -> 149 min; peak forces unchanged, reached about twice as late. FRR check: S0 unrestrained with two layers 132 min at D+L (2 h met); NBC D-2.6.1.F 31.8 mm row gives 2 h for M/D >= 75 (C3: 79).

## K_NS/K_PS during the hybrid tests (2026-12-04)
Every fire time step now records `kt` (K_PS, specimen axial tangent) and `kns` (K_NS, substructure tangent: K for linear springs, the Hysteretic spring tangent for the nonlinear restraint). Tool: a fourth chart in the fire history panel and a small-multiples + table section in the overview; exports: `fig_k_ratio.png`, a table, `k_ratio_summary.csv`, and the columns K_PS_kN_per_mm, K_NS_kN_per_mm, K_NS_over_K_PS in each history CSV. All fire runs were rerun (results unchanged).

## Design summary and S2E revised (2026-12-06)
`python design_summary.py` writes `out/design_summary.json` (run `make_datajs.py` after), shown in the tool's new "Design summary" tab.

For every case it lists:
- the NBC 2020 / CSA S16-24 / CSA O86 criteria the design meets, misses, did not check, or takes as a project assumption;
- what each deviation resulted in;
- how it moves the test parameters: C3 η, K_NS, K_NS/K_PS, P0, peak force, peak time, loss of stability, F < 50% P0 and end of run (EN or heat.py).

Cases that significantly miss criteria:
- **S2E**, Type LD MRF. It misses 27.4.2.1 (C3 is Class 3), 27.4.2.2 (strong column, 0.25 / 0.43 at C3), 27.4.3 (panel zone 7.8 at C3) and 27.4.4.2(b) (moment connections to column webs).
- **S1E.** C3 is Class 3 in a braced bay (27.5.5.2), and C3 is designed with RdRo 1.3 although members in compression need 1.0 (27.1.2).
- **E2.** The W310x97 links are Class 3 (27.7.3.1), C3 is a Class 3 EBF column (27.7.13.1), the link-to-column connections need qualification tests (27.7.9.1), and the force cap for C3 is 1.3 instead of 1.0.

**S2E_R** ("S2E revised", its own tab in the Planner) is S2E redesigned as a Type MD MRF (Rd 3.5, Ro 1.5) with designs.py (maryam-golestani/hft-planning, seismic branch):
- W360x79 RBS girders and capacity-designed columns;
- C3 at η 0.93 in the column-stability check;
- K_NS 92.6 kN/mm, K_NS/K_PS 0.142, P0 1017 kN;
- peak 2372 kN at 63 min (EN).

It is defined in model.py (MFSEC / COLSEC 'S2E_R'). It is checked by `lateral.py --mf S2E_R` with MD parameters and run by `ambient.py S2E_R` and `braced_c3.py S2E_R --heat=both`. The extra CISC shapes it needs come from data/cisc_shapes.json.

For S1E and E2, a compliant version needs C3 out of the seismic system, which makes them low-restraint cases like W1, so no revised version was added.

## Reference designs: the six main designs (2026-12-07, branch maryam)
M: `refdesigns/` holds a self-contained copy of the designs.py pipeline (maryam-golestani/hft-planning, seismic branch) and the six
main candidate designs for the test, all 6-storey Winnipeg office buildings with C3 = W310x97, designed from scratch by that pipeline
(own model, loads and checks; NBC 2020 dynamic-procedure wind where fn < 1 Hz): MFP_66 / MFP_65 (perimeter MRFs, interior gravity),
MF6_WPG / MFU_65 (moment connections on all gridlines), MFC_66 / MFC_65 (central MRFs through C3, perimeter gravity); _65 = 6-5-5-6 m
bays, others 6-6-6-6. C3 eta 0.71-0.95, K_NS 15.2-162.0 kN/mm (beta 0.023-0.248), P0 654-1119 kN, EN fire failure 115 min (MFP_66) to
> 180 min. See refdesigns/README.md for the table and caveats (MFC torsion B at the 1.7 threshold). The tool shows them as their own
Planner tabs (3D model, member checks, fire run from data/ambient_<key>.json + data/refdesigns.json) and in a new "Reference designs"
section; data flows via out/refdesigns.json and make_datajs.py.

## MFV_107: Vancouver MD MRF with C3 designed as W310x107 (2026-12-07, branch maryam)
M: seventh reference design, the Vancouver seismic counterpart (Masoud's S2E hazard, Type MD MRF, Rd 3.5 Ro 1.5, refdesigns/
pipeline, designs.C3SEC): C3 is designed as W310x107, whose flange b/2t = 9.0 < 170/sqrt(350) = 9.09 is genuinely Class 2, so
S16-24 27.2.3.1 is met with no column-class project assumption; the physical test then substitutes the W310x97 specimen (-5% A,
-10% Ix; about 7% over if judged as the design column). There is no CISC W310x101 (that is the soft-metric W12x68), so W310x107
is the shape used. C3 eta 0.965 (27.2.3.2 capacity-design stability, Cr 3473), K_NS 88.6 kN/mm (beta 0.135), P0 1077 kN, EN fire
peak 2376 kN at 63 min, survives the full 180 min (the fire model's 1-DOF column is the W310x97 specimen in every case, so the
run already represents the substitution). Same RBS girders and column family as MFV_MD; only the column above C3 relaxes
W310x500 -> W310x454. Own Planner tab + Reference designs row.

## Middle-frame layouts, 107-design / 97-check scheme (2026-12-07, branch maryam)
M: three more reference-design studies with the refdesigns/ pipeline, all on Masoud's current base (main 3705810 / maryam 2644148;
his S2 loads and S2E hazard), full NBC 2020 / CSA S16-24 checks (dynamic wind, seismic, drift, torsion, Clause 27 where it applies;
mrf_capacity is now MFLINES-aware: shear-tab beams are not moment connections, gravity columns get no 27.2 joint checks). Every new
design uses C3 = W310x107 (Class 2) and is then re-checked once with the W310x97 specimen swapped in (check97.py, out/check97.json).
Winnipeg: MW1_107 (middle gridline only: passes, eta 0.58 designed / 0.79 as 97, K_NS 108.4, B 1.50 after drift-driven column
upsizing) and MW3_107 (middle three gridlines: passes, eta 0.66 / 0.92 as 97, K_NS 86.9, B 1.50/1.29, P0 1065). Vancouver: MV3_107
(middle three as SFRS) is NOT feasible - B and drift pass but the concentrated RBS girder capacities fail the fixed C3 in 27.2.3.2
at 1.05 (1.09 as 97) - so all five gridlines (MFV_107, 0.97 designed / 1.00 as 97) stands as the Vancouver design. MW1/MW3 are
Planner tabs + Reference designs rows (new "C3 checked as W310x97" column); MV3_107 kept as a finding (design_MV3_107.json).

## MFP_66 / MFC_66 redesigned: resize artifact removed (2026-12-07, branch maryam)
M: the first MFP_66 and MFC_66 were designed while the drift/acceleration resize blocked storey 1-2 column bumps, so all wind
stiffening piled into storeys 3-6 (upper columns at W310x500 under light lower storeys). Redesigned with the fixed handler:
schedules taper normally and the published numbers change to MFP_66 eta 0.79, K_NS 14.9, P0 1111, fire fail 115 min; MFC_66
eta 0.81, K_NS 111.1 (beta 0.170, was 162/0.248 with the artifact), P0 978, B 1.50/1.37 (the old "B 1.72 at the NBC threshold"
caveat is gone), peak 2466 kN at 61 min, > 180 min. MFC_66 and MW1_107 (same layout, 107-designed) now agree (K 111 vs 108).
Tool tables, notes and refdesigns.json updated.
