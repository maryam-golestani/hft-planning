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

## The nine designs

All: 6 storeys, office, Winnipeg (seismic SC0), 4×4 bays, storey 3.8 m
(ground 4.5 m), C3 = W310×97 fixed at ground-storey mid-plan, repo column
orientations, composite girders, every design checked by this pipeline
(dynamic-procedure NBC wind where fn < 1 Hz, drift, strength, stability,
S16-24 Clause 27 where applicable). Fire: D + 0.25L + 0.25S, 1 layer 15.9 mm
Type X, ISO 834, EN 1993-1-2, linear spring K_NS (K_PS = EA/L = 654 kN/mm).

| key     | lateral system                              | bays (m) | C3 η | K_NS | K/654 | P0 (kN) | peak (kN, min) | end of run |
|---------|---------------------------------------------|----------|------|------|-------|---------|----------------|------------|
| MFP_66  | perimeter MRFs, interior gravity (shear tabs) | 6-6-6-6 | 0.79 | 14.9 | 0.023 | 1111    | 1472 at 77     | 115 min    |
| MFP_65  | perimeter MRFs, interior gravity              | 6-5-5-6 | 0.71 | 23.8 | 0.036 | 778     | —              | > 180 min  |
| MF6_WPG | moment connections on all gridlines           | 6-6-6-6 | 0.95 | 73.8 | 0.113 | 1078    | 2266 at 66     | 176 min    |
| MFU_65  | moment connections on all gridlines           | 6-5-5-6 | 0.93 | 103.1| 0.158 | 782     | —              | > 180 min  |
| MFC_66  | central MRFs through C3, perimeter gravity    | 6-6-6-6 | 0.81 | 111.1| 0.170 | 978     | 2466 at 61     | > 180 min  |
| MFC_65  | central MRFs through C3, perimeter gravity    | 6-5-5-6 | 0.71 | 158.5| 0.242 | 654     | —              | > 180 min  |
| MFV_107 | Vancouver Type MD MRF, all gridlines; C3 designed as W310×107 | 6-6-6-6 | 0.97 | 88.6 | 0.135 | 1077 | 2376 at 63 | > 180 min  |
| MW1_107 | Winnipeg, only the middle gridline (C) each way is a moment frame; C3 designed W310×107 (as-97: 0.79) | 6-6-6-6 | 0.58 | 108.4 | 0.166 | 988 | 2455 | > 180 min |
| MW3_107 | Winnipeg, middle three gridlines (B/C/D) as moment frames; C3 designed W310×107 (as-97: 0.92) | 6-6-6-6 | 0.66 | 86.9 | 0.133 | 1065 | 2357 at 64 | > 180 min |

Reading the family: the lateral layout, not member upsizing, is the
code-legitimate lever on K_NS. Perimeter MRFs leave the C3 gridlines on shear
tabs (K ≈ 15–24); making every connection moment-resisting adds all four
girders at C3's top (K ≈ 74–103); putting the MRFs on the two central
gridlines concentrates the stiffest beams at C3 (K ≈ 110). The 6-5-5-6
variants shorten the bays beside C3 (beam axial-restraint stiffness ∝ 1/L³
through EI/L³ of the girders), but lose tributary area, so η and P0 drop.

The design-with-107 / check-with-97 scheme (check97.py, out/check97.json): a
design converges with C3 = W310×107, then check_all reruns once with the
W310×97 specimen swapped in and nothing resized. Results: MW1_107 0.792,
MW3_107 0.923, MFV_107 1.001 (within the 2% tolerance), MV3_107 1.087.

MW1_107 / MW3_107 answer the Winnipeg layout question: only the middle
gridline, or the middle three, as the lateral system. Both pass every
NBC 2020 / CSA S16-24 check. The middle-only layout needs heavier gravity
columns for wind drift (h/500), which as a side effect brings torsion B down
to 1.50 from MFC_66's 1.72; its C3 ends lightly worked (0.58 designed / 0.79
as 97) because the stiffened neighbours take wind moment off it. The
middle-three layout is the better-behaved version: B 1.50/1.29, drift
h/1056, C3 at 0.66 designed / 0.92 as the 97 specimen.

MV3_107 (Vancouver, middle three gridlines as the SFRS, Type MD MRF): NOT
feasible. Torsion (B 1.51 < 1.7) and seismic drift (2.2% < 2.5%) pass, but
concentrating the SFRS on three frames grows the RBS girders, and their
probable moments land on C3 from both axes at once: the fixed specimen
column fails 27.2.3.2 at 1.05 designed as W310×107 (1.09 as W310×97), and
it cannot be upsized. The design file is kept (out/design_MV3_107.json,
converged: false) as the record; the Vancouver answer is all five gridlines
= MFV_107.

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

Resize-artifact note (2026-12-07): MFP_66 and MFC_66 were first designed
while the drift/acceleration resize still blocked storey 1-2 column bumps,
so their wind stiffening piled into storeys 3-6 (every upper column reached
W310x500). Both were redesigned with the fixed handler: column steel now
tapers normally (MFP_66 226->179, MFC_66 342->226), and the honest numbers
are MFP_66 eta 0.79 / K 14.9, MFC_66 eta 0.81 / K 111.1 / B 1.50. The old
MFC_66 figures (K 162, B 1.72 "at the NBC threshold") included the artifact:
with the corrected schedule the heavier ground-storey gravity columns keep
torsion in check and the central-MRF layout no longer sits at the limit.

Caveats carried with the central-MRF pair: nothing in NBC/S16 requires the
SFRS on the perimeter and the plan is symmetric, so the layout is allowed;
partial-wind torsion (NBC Case B) is still resisted partly by the shear-tab
gravity frames, which were not designed as an SFRS - state this when the
layout is presented.
