# HFT Planning

Planning models for hybrid fire tests (HFT) of the ground-floor column C3: W310x97 steel and 297 x 298 glulam, Canadian basis (NBC 2020, CSA S16, CSA O86).

- `hfp-tool-draft.html`: interactive planning tool, with a 3D model, SAP2000-style 2D views, member checks, virtual hybrid fire tests, section thermal analysis comparison, braced-bay candidates and draft paper comparisons. Open it directly, or start `run_tool.bat` (`python serve.py`) to get the Run models and Export buttons.
- Building and fire models (OpenSeesPy): `model.py`, `ambient.py`, `sweep.py`, `fire.py`, `heat.py`, `braced_c3.py`, `travel.py` (travelling fire, paused).
- Code_Aster checks: `aster_export.py`, `aster_heat.py`, `run_aster_all.py`, `compare_aster.py`, `compare_heat.py`; input files in `aster/`.
- Results: `out/` (model output), `data/` (copies the tool reads, plus `hfp-data.js`); `make_datajs.py` rebuilds the bundle.
- `export.py`: report in Word, PDF and LaTeX, a Jupyter notebook, CSV/JSON data and figures, written to `exports/` (not tracked).

Fire exposure is the ISO 834 standard fire in every model; runs differ only in the section thermal analysis (EN simplified code method, or 2D heat transfer with heat.py, verified against Code_Aster).

Python 3.12 with openseespy and numpy; export.py also installs matplotlib, python-docx and reportlab on first use.

## Reference designs (branch `seismic`)

Twelve code-designed buildings (24 × 24 m, 6 m bays, 3.81 m storeys). In each one C3 is kept as the W310×97 specimen:

| Key | System | Site |
|---|---|---|
| MF6_WPG, MF12_WPG | moment frame, all beam ends moment-connected (S16 Type MD MRF) | Winnipeg (SC0) |
| MF6_MTL, MF12_MTL | moment frame, Type MD MRF with RBS | Montreal (SC4) |
| W1_6, W1_12 | X braces in end bays, tension-only, wind design | Winnipeg |
| W2_6, W2_12 | diagonals into C3's top, tension-only, wind design | Winnipeg |
| E1_6, E1_12 | diagonals into C3's top, Type LD CBF | Vancouver |
| E2_6, E2_12 | Type D EBF, links beside C3 | Vancouver |

Bracing runs on both gridlines through C3, and the same layout is repeated on the perimeter gridlines to resist torsion.

    python designs.py [key ...]      # size members -> out/design_<key>.json
    python run_designs.py [key ...]  # ambient + K_sub + pushover + EN fire runs (OpenSees only) -> out/designs.json
    python make_datajs.py            # bundle for hfp-tool-draft.html ("Reference designs" buttons and tab)

`designs.py` checks the following:
- NBC 2020 combinations with wind and earthquake in ±X/±Y, notional loads and U2;
- the ESFP with computed periods, accidental torsion and drift limits;
- CSA S16-24 member checks by section class (`s16.py`);
- Clause 27 capacity design (CBF 27.5/27.6, EBF 27.7 simplified, MRF 27.2/27.3).

### Masoud's layouts, designed with our code

His buildings from [masoud-adelzadeh/hft-planning](https://github.com/masoud-adelzadeh/hft-planning) are rebuilt in `model.py` (`MASOUD`, keys `M_<his name>`) and sized by `designs.py`, so they can be compared with his own designs:

| Key | His layout | Site |
|---|---|---|
| M_S01 | his base building (S0/S1): perimeter bracing only | Winnipeg |
| M_S1W, M_S1E | chevrons in the two bays beside C3 on gridline C (wind / Type LD CBF) | Winnipeg / Vancouver |
| M_S1V | V braces beside C3, wind | Winnipeg |
| M_W1 | tension-only X braces in the end bays of gridline C, wind | Winnipeg |
| M_W2, M_E1 | one diagonal per bay into C3's top (tension-only wind / Type LD CBF) | Winnipeg / Vancouver |
| M_E2 | EBF links beside C3 on gridline C | Vancouver |
| M_S2, M_S2E | his S2 moment frame, 6 storeys | Winnipeg / Vancouver |

His S01 perimeter bracing is kept in every braced case. His timber buildings (T01, T2) are not included, because `designs.py` sizes steel only: chevrons in the two middle bays of the X perimeter lines, X braces in the two middle bays of the Y perimeter lines. Only his gridline-C braces are tension-only in M_W1/M_W2. In M_E2 the EBF works together with the perimeter CBF in X, so RdRo is the CBF value (NBC 4.1.8.9(4)). M_S2E is designed as our Type MD MRF with RBS (his S2E was Type LD).

    python designs.py M_S01 M_S1W M_S1E M_S1V M_W1 M_W2 M_E1 M_E2 M_S2 M_S2E
    python run_designs.py M_S01 M_S1W M_S1E M_S1V M_W1 M_W2 M_E1 M_E2 M_S2 M_S2E
    python masoud_results.py PATH_TO_HIS_CLONE   # his K_sub, P0, C3 utilization, fire times -> out/masoud_results.json
    python make_datajs.py

The tool shows them under "Masoud's layouts, our design" in the Planner, and in a his-vs-ours table on the Reference designs tab.

### Overview: all cases

The Planner has Masoud's "Overview: all cases" table (one row per case: elevation through C3, loads, η, K, β, peak force, time to 50% P₀, end of run) for the test matrix, our reference designs and his layouts. An extra column plots the C3 force against time for both section-temperature methods (EN simplified and 2D heat transfer). The heat-transfer runs of the designs are added with

    python run_designs.py --ht [key ...]   # linear-restraint hybrid test with heat.py temperatures -> 'fire_ht' in out/designs.json

Vancouver spectral values at T ≥ 0.5 s are NBC 2015 placeholders. `ambient.py` now uses unreduced L in the fire combinations and S16 class-based column checks.
