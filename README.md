# HFT Planning

Planning models for hybrid fire tests (HFT) of the ground-floor column C3: W310x97 steel and 297 x 298 glulam, Canadian basis (NBC 2020, CSA S16, CSA O86).

- `hfp-tool-draft.html`: interactive planning tool, with a 3D model, SAP2000-style 2D views, member checks, virtual hybrid fire tests, section thermal analysis comparison, braced-bay candidates and draft paper comparisons. Open it directly, or start `run_tool.bat` (`python serve.py`) to get the Run models and Export buttons.
- Building and fire models (OpenSeesPy): `model.py`, `ambient.py`, `sweep.py`, `fire.py`, `heat.py`, `braced_c3.py`, `travel.py` (travelling fire, paused).
- Code_Aster checks: `aster_export.py`, `aster_heat.py`, `run_aster_all.py`, `compare_aster.py`, `compare_heat.py`; input files in `aster/`.
- Results: `out/` (model output), `data/` (copies the tool reads, plus `hfp-data.js`); `make_datajs.py` rebuilds the bundle.
- `export.py`: report in Word, PDF and LaTeX, a Jupyter notebook, CSV/JSON data and figures, written to `exports/` (not tracked).

Fire exposure is the ISO 834 standard fire in every model; runs differ only in the section thermal analysis (EN simplified code method, or 2D heat transfer with heat.py, verified against Code_Aster).

Python 3.12 with openseespy and numpy; export.py also installs matplotlib, python-docx and reportlab on first use.
