# Reference designs (the main designs for the hybrid fire test)

Self-contained copy of the design pipeline from maryam-golestani/hft-planning
(branch `seismic`). It designs complete NBC 2020 / CSA S16-24 buildings from
scratch — its own OpenSeesPy model, gravity/wind/seismic loads, member checks,
iteration to code-minimum sections — and then runs the EN 1993-1-2 hybrid fire
simulation on C3. It is independent of the model/lateral/ambient scripts in
the repo root (same lineage, different code): run it from inside this folder.

```
cd refdesigns
python run_designs.py MF6_WPG          # redesign + recheck one key
python run_designs.py                  # all keys with an out/design_<key>.json
```

Outputs land in `refdesigns/out/`: `design_<key>.json` (member-by-member
checks), `designs.json` (summary incl. the fire run), `ambient_<key>.json`
(the 3D model + C3 combos in the planner's ambient format). To refresh the
web tool after a rerun, copy the changed `ambient_<key>.json` to the repo's
`out/`, rebuild `out/refdesigns.json` (six-key subset of `designs.json` with
`bays`/`lateral_lines` added), and run `python make_datajs.py` in the root.

## The seven designs

All: 6 storeys, office, Winnipeg (seismic SC0), 4×4 bays, storey 3.8 m
(ground 4.5 m), C3 = W310×97 fixed at ground-storey mid-plan, repo column
orientations, composite girders, every design checked by this pipeline
(dynamic-procedure NBC wind where fn < 1 Hz, drift, strength, stability,
S16-24 Clause 27 where applicable). Fire: D + 0.25L + 0.25S, 1 layer 15.9 mm
Type X, ISO 834, EN 1993-1-2, linear spring K_NS (K_PS = EA/L = 654 kN/mm).

| key     | lateral system                              | bays (m) | C3 η | K_NS | K/654 | P0 (kN) | peak (kN, min) | end of run |
|---------|---------------------------------------------|----------|------|------|-------|---------|----------------|------------|
| MFP_66  | perimeter MRFs, interior gravity (shear tabs) | 6-6-6-6 | 0.91 | 15.2 | 0.023 | 1119    | 1485 at 100    | 115 min    |
| MFP_65  | perimeter MRFs, interior gravity              | 6-5-5-6 | 0.71 | 23.8 | 0.036 | 778     | —              | > 180 min  |
| MF6_WPG | moment connections on all gridlines           | 6-6-6-6 | 0.95 | 73.8 | 0.113 | 1078    | 2266 at 66     | 176 min    |
| MFU_65  | moment connections on all gridlines           | 6-5-5-6 | 0.93 | 103.1| 0.158 | 782     | —              | > 180 min  |
| MFC_66  | central MRFs through C3, perimeter gravity    | 6-6-6-6 | 0.89 | 162.0| 0.248 | 960     | 2692           | > 180 min  |
| MFC_65  | central MRFs through C3, perimeter gravity    | 6-5-5-6 | 0.71 | 158.5| 0.242 | 654     | —              | > 180 min  |
| MFV_107 | Vancouver Type MD MRF, all gridlines; C3 designed as W310×107 | 6-6-6-6 | 0.97 | 88.6 | 0.135 | 1077 | 2376 at 63 | > 180 min  |

Reading the family: the lateral layout, not member upsizing, is the
code-legitimate lever on K_NS. Perimeter MRFs leave the C3 gridlines on shear
tabs (K ≈ 15–24); making every connection moment-resisting adds all four
girders at C3's top (K ≈ 74–103); putting the MRFs on the two central
gridlines concentrates the stiffest beams at C3 (K ≈ 160). The 6-5-5-6
variants shorten the bays beside C3 (beam axial-restraint stiffness ∝ 1/L³
through EI/L³ of the girders), but lose tributary area, so η and P0 drop.

MFV_107 (Vancouver, Masoud's S2E hazard, Type MD MRF, Rd 3.5 Ro 1.5): the
clean fix for the column-class problem. W310×97 is Class 3 (flange b/2t =
9.9 > 170/√350 = 9.09), which S16-24 27.2.3.1 does not allow for an MD MRF
column; W310×107 sits at b/2t = 9.0 < 9.09, genuinely Class 2, so the design
is fully compliant with no project assumption (C3 η 0.965 under 27.2.3.2
capacity-design stability, Cr 3473 kN). The physical test then substitutes
the W310×97 specimen (−5% A, −10% Ix; judged as the design column it would
sit about 7% over). The fire model's 1-DOF column is the W310×97 specimen in
every case, so the hybrid run already represents this substitution. Same
W360×79 RBS girders and column family as MFV_MD (the 97-with-assumption
version in the fork); only the column above C3 relaxes W310×500 → W310×454.
There is no CISC W310×101 — that name is the soft-metric W12×68 — so the
next shape above the specimen, W310×107, is used.

Caveats carried with the central-MRF pair: nothing in NBC/S16 requires the
SFRS on the perimeter and the plan is symmetric, so the layout is allowed,
but it is torsionally soft — MFC_66's B = 1.72 sits at the NBC 1.7 threshold
(static procedure still permitted with the forces NBC prescribes), and
partial-wind torsion (Case B) is resisted mostly by the shear-tab perimeter
frames, which were not designed as an SFRS. Tremblay's ENGR 522 practice is
the MFP pair (SFRS on the perimeter, interior gravity columns on shear tabs);
the all-gridline space frame is a common idealization, heavier on connections.
