# HFT reference buildings - moment-frame designs: OpenSees handoff

Complete description of every moment-frame design in the project (Masoud's S2 family and the reference
designs on branch maryam-int), enough to rebuild each as a linear elastic 3D OpenSees frame model.
Machine-readable sources of truth in the repo: `out/ambient_<key>.json` (every element with its section,
end-node indices and unit-load-case member forces; node coordinates in metres), `out/design_<key>.json` and
`out/refdesigns.json` (reference designs: sections, checks, fire run), `out/lateral.json` (S2/S2E/S2E_R),
`out/check97.json` (W310x97 substitution checks), `data/cisc_shapes.json` (CISC section properties).

## Modelling rules common to every building

- Plan: 4 x 4 bays; X gridlines A-E, Y gridlines 1-5. 6 m bays unless the design lists bay widths.
- Storeys: N x 3810 mm, all equal. Column bases fully fixed. Rigid diaphragm at each floor (master node
  fixed in UZ, RX, RY; lateral analysis gets no slab flexural stiffness beyond the composite girders).
- The test column C3 is the ground-storey column at plan centre (gridline C-3; i = j = 2; storey 1).
  Physical specimen: W310x97 (A 12300 mm2, Ix 222e6 mm4, Iy 72.4e6 mm4); 1-DOF fire model length 3759 mm,
  EA/L = 654 kN/mm.
- Steel: CSA G40.21 350W. E = 200000 MPa, G = 77000 MPa, Fy = 350 MPa (RyFy = 385 MPa in capacity design).
- Column orientation ('repo' rule, all designs here): every column bends about its strong axis in the
  X-direction frames (X girders frame into the flanges) and about its weak axis in the Y frames.
- Composite floors: 76 mm deck + 65 mm cover (140 mm slab), f'c 25 MPa, n = 8.9, b_e = 1500 mm.
  Moment-frame girders: I = 0.6 Ie + 0.4 Is with Ie = Is + 0.85 (It - Is) (hogging at columns); for
  W410x60 this gives 2.04 Is. Secondary infill beams W310x33 at bay thirds along X, pinned, 3.83 Is.
  Strength checks use the bare steel section.
- Connections: on moment-frame lines every beam end is rigid. On gravity lines, beam ends at columns are
  shear tabs, modelled as zeroLength rotational springs k_theta = 2 E I_girder / L about the bending axis.
- RBS (where flagged): flange cut c = 0.25 b, Z_RBS = Zx - 2 c t (d - t), plastic hinge at
  x = 0.625 b + 0.375 d from the column face. Member stiffness uses the gross girder.
- Loads (Masoud's values at every site): floor D = 4.65 kPa (incl. 1.0 partitions, 0.5 ceiling/MEP),
  roof D = 4.15 kPa, office L = 2.4 kPa with NBC area reduction, S = 1.72 kPa (Winnipeg snow kept for all
  sites), perimeter wall 1.1 kPa.
- Fire interface quantities: P0 = C3 axial force under D + 0.25L + 0.25S (L unreduced); K_NS = F/delta at
  the top node of C3 with C3 removed and a unit vertical load applied there; beta = K_NS / 654.
- Hazard: Winnipeg q50 = 0.45 kPa, Sa(0.2) = 0.08 (SC1: no Clause 27). Vancouver (Masoud's S2E values)
  q50 = 0.45 kPa, Sa(0.2) = 1.10, Sa(0.5) = 0.82, Sa(1.0) = 0.47, Sa(2.0) = 0.28, site class C.
- Wind: NBC 2020 4.1.7 Dynamic Procedure (all these frames have fn < 1 Hz); SLS drift h/500 at q10 = 0.75 q50.
- All designs below passed the full NBC 2020 / CSA S16-24 checks of designs.py (strength incl. stability
  and notional loads, drift, torsion B, wind acceleration, Clause 27 capacity design where it applies)
  unless stated otherwise. 'Checked as W310x97' = same building, C3 swapped to the specimen, no resizing.

Validation targets (periods, K_NS, P0, C3 utilizations, drift) are given per design so a rebuilt model
can be verified against ours.

# Reference designs (ours, refdesigns/ pipeline)

## MFP_66 - Type MD MRF, Winnipeg

- Lateral system: moment-frame lines: X frames on gridlines 1,5 (Y positions), Y frames on gridlines A,E (X positions); all other lines are gravity frames on shear tabs
- Bays: X 6.0-6.0-6.0-6.0 m, Y 6.0-6.0-6.0-6.0 m; N = 6
- C3 section: W310x97
- C3 checks: worst ULS eta 0.792 (C4 1.25D+1.4W+0.5L -Y; Cf 1350 kN, Cr 3135 kN); gravity eta 0.522; fire-start eta 0.354
- Validation: T (s) {'Y': 1.6661, 'X': 1.2693, 'R': 0.9441}; K_NS 14.95 kN/mm (beta 0.023); P0 1111 kN; EN fire peak 1471.5 kN at 77.0 min, fails 115.0 min; drift X {'seis': 0.0007, 'B': 1.197, 'wind_h_over': 993}, Y {'seis': 0.001, 'B': 1.097, 'wind_h_over': 539}

Columns:

| storey | corner | edge | interior | C3 (C-3) | above C3 |
|---|---|---|---|---|---|
| 1 | W310x202 | W310x226 | W310x202 | W310x97 | — |
| 2 | W310x202 | W310x226 | W310x202 | — | W310x97 |
| 3 | W310x179 | W310x179 | W310x179 | — | W310x179 |
| 4 | W310x179 | W310x179 | W310x179 | — | W310x179 |
| 5 | W310x179 | W310x179 | W310x179 | — | W310x179 |
| 6 | W310x179 | W310x179 | W310x179 | — | W310x179 |

Floor framing (bare sections; composite factors per the rules above; gravity-line ends on shear tabs):

| floor | X girders | Y beams |
|---|---|---|
| 1 | W410x74 on A,E; W460x61 on B,C,D | W410x74 on 1,5; W460x61 on 2,3,4 |
| 2 | W410x74 on A,E; W460x61 on B,C,D | W410x74 on 1,5; W460x61 on 2,3,4 |
| 3 | W410x60 on B,C,D; W410x74 on A,E | W410x60 on 2,3,4; W410x74 on 1,5 |
| 4 | W410x60 on B,C,D; W410x74 on A,E | W410x60 on 2,3,4; W410x74 on 1,5 |
| 5 | W410x60 on B,C,D; W410x74 on A,E | W410x60 on 2,3,4; W410x74 on 1,5 |
| 6 | W360x39 on B,C,D; W410x74 on A,E | W360x39 on 2,3,4; W410x74 on 1,5 |

## MFP_65 - Type MD MRF, Winnipeg

- Lateral system: moment-frame lines: X frames on gridlines 1,5 (Y positions), Y frames on gridlines A,E (X positions); all other lines are gravity frames on shear tabs
- Bays: X 6.0-5.0-5.0-6.0 m, Y 6.0-5.0-5.0-6.0 m; N = 6
- C3 section: W310x97
- C3 checks: worst ULS eta 0.711 (C4 1.25D+1.4W+0.5L +Y; Cf 953 kN, Cr 3135 kN); gravity eta 0.372; fire-start eta 0.248
- Validation: T (s) {'Y': 1.6235, 'X': 1.2166, 'R': 0.9229}; K_NS 23.77 kN/mm (beta 0.036); P0 778 kN; EN fire peak 1359.0 kN at 80.0 min, > 180 min; drift X {'seis': 0.0006, 'B': 1.205, 'wind_h_over': 957}, Y {'seis': 0.0009, 'B': 1.098, 'wind_h_over': 502}

Columns:

| storey | corner | edge | interior | C3 (C-3) | above C3 |
|---|---|---|---|---|---|
| 1 | W310x158 | W310x179 | W310x158 | W310x97 | — |
| 2 | W310x158 | W310x179 | W310x158 | — | W310x97 |
| 3 | W310x158 | W310x158 | W310x158 | — | W310x158 |
| 4 | W310x158 | W310x158 | W310x158 | — | W310x158 |
| 5 | W310x158 | W310x158 | W310x158 | — | W310x158 |
| 6 | W310x158 | W310x158 | W310x158 | — | W310x158 |

Floor framing (bare sections; composite factors per the rules above; gravity-line ends on shear tabs):

| floor | X girders | Y beams |
|---|---|---|
| 1 | W360x79 on B,C,D; W360x91 on A,E | W360x79 on 2,3,4; W360x91 on 1,5 |
| 2 | W360x79 on B,C,D; W360x91 on A,E | W360x79 on 2,3,4; W360x91 on 1,5 |
| 3 | W360x91 on A,E; W410x60 on B,C,D | W360x91 on 1,5; W410x60 on 2,3,4 |
| 4 | W360x91 on A,E; W410x60 on B,C,D | W360x91 on 1,5; W410x60 on 2,3,4 |
| 5 | W360x91 on A,E; W410x60 on B,C,D | W360x91 on 1,5; W410x60 on 2,3,4 |
| 6 | W360x39 on B,C,D; W360x91 on A,E | W360x39 on 2,3,4; W360x91 on 1,5 |

## MF6_WPG - Type MD MRF, Winnipeg

- Lateral system: every connection on every gridline is a moment connection (space frame)
- Bays: X 6.0-6.0-6.0-6.0 m, Y 6.0-6.0-6.0-6.0 m; N = 6
- C3 section: W310x97
- C3 checks: worst ULS eta 0.946 (C4 1.25D+1.4W+0.5L -Y; Cf 1310 kN, Cr 3135 kN); gravity eta 0.507; fire-start eta 0.344
- Validation: T (s) {'Y': 1.6235, 'X': 1.1284, 'R': 1.0731}; K_NS 73.85 kN/mm (beta 0.113); P0 1078 kN; EN fire peak 2265.7 kN at 66.0 min, fails 176.0 min; drift X {'seis': 0.0006, 'B': 1.291, 'wind_h_over': 1322}, Y {'seis': 0.0009, 'B': 1.137, 'wind_h_over': 612}

Columns:

| storey | corner | edge | interior | C3 (C-3) | above C3 |
|---|---|---|---|---|---|
| 1 | W310x97 | W310x129 | W310x143 | W310x97 | — |
| 2 | W310x97 | W310x129 | W310x143 | — | W310x97 |
| 3 | W310x107 | W310x107 | W310x107 | — | W310x107 |
| 4 | W310x107 | W310x107 | W310x107 | — | W310x107 |
| 5 | W310x107 | W310x107 | W310x107 | — | W310x107 |
| 6 | W310x107 | W310x107 | W310x107 | — | W310x107 |

Floor framing (bare sections; composite factors per the rules above; gravity-line ends on shear tabs):

| floor | X girders | Y beams |
|---|---|---|
| 1 | W460x61 on all lines | W460x61 on all lines |
| 2 | W460x61 on all lines | W460x61 on all lines |
| 3 | W360x79 on all lines | W360x79 on all lines |
| 4 | W360x79 on all lines | W360x79 on all lines |
| 5 | W360x79 on all lines | W360x79 on all lines |
| 6 | W360x45 on all lines | W360x45 on all lines |

## MFU_65 - Type MD MRF, Winnipeg

- Lateral system: every connection on every gridline is a moment connection (space frame)
- Bays: X 6.0-5.0-5.0-6.0 m, Y 6.0-5.0-5.0-6.0 m; N = 6
- C3 section: W310x97
- C3 checks: worst ULS eta 0.925 (C4 1.25D+1.4W+0.5L -Y; Cf 957 kN, Cr 3135 kN); gravity eta 0.373; fire-start eta 0.249
- Validation: T (s) {'Y': 1.5865, 'X': 1.0839, 'R': 1.0515}; K_NS 103.14 kN/mm (beta 0.158); P0 782 kN; EN fire peak 2320.4 kN at 64.0 min, > 180 min; drift X {'seis': 0.0006, 'B': 1.299, 'wind_h_over': 1205}, Y {'seis': 0.0009, 'B': 1.137, 'wind_h_over': 520}

Columns:

| storey | corner | edge | interior | C3 (C-3) | above C3 |
|---|---|---|---|---|---|
| 1 | W310x97 | W310x97 | W310x107 | W310x97 | — |
| 2 | W310x97 | W310x97 | W310x107 | — | W310x97 |
| 3 | W310x107 | W310x107 | W310x107 | — | W310x107 |
| 4 | W310x107 | W310x107 | W310x107 | — | W310x107 |
| 5 | W310x107 | W310x107 | W310x107 | — | W310x107 |
| 6 | W310x107 | W310x107 | W310x107 | — | W310x107 |

Floor framing (bare sections; composite factors per the rules above; gravity-line ends on shear tabs):

| floor | X girders | Y beams |
|---|---|---|
| 1 | W360x79 on all lines | W360x79 on all lines |
| 2 | W360x79 on all lines | W360x79 on all lines |
| 3 | W360x79 on all lines | W360x79 on all lines |
| 4 | W360x79 on all lines | W360x79 on all lines |
| 5 | W360x79 on all lines | W360x79 on all lines |
| 6 | W360x45 on all lines | W360x45 on all lines |

## MFC_66 - Type MD MRF, Winnipeg

- Lateral system: moment-frame lines: X frames on gridlines 3 (Y positions), Y frames on gridlines C (X positions); all other lines are gravity frames on shear tabs
- Bays: X 6.0-6.0-6.0-6.0 m, Y 6.0-6.0-6.0-6.0 m; N = 6
- C3 section: W310x97
- C3 checks: worst ULS eta 0.805 (C4 1.25D+1.4W+0.5L -Y; Cf 1189 kN, Cr 3135 kN); gravity eta 0.46; fire-start eta 0.312
- Validation: T (s) {'Y': 1.7, 'R': 1.5977, 'X': 1.3576}; K_NS 111.12 kN/mm (beta 0.17); P0 978 kN; EN fire peak 2465.9 kN at 61.0 min, > 180 min; drift X {'seis': 0.0009, 'B': 1.496, 'wind_h_over': 889}, Y {'seis': 0.0012, 'B': 1.368, 'wind_h_over': 510}

Columns:

| storey | corner | edge | interior | C3 (C-3) | above C3 |
|---|---|---|---|---|---|
| 1 | W310x226 | W310x313 | W310x342 | W310x97 | — |
| 2 | W310x226 | W310x313 | W310x342 | — | W310x158 |
| 3 | W310x226 | W310x253 | W310x313 | — | W310x313 |
| 4 | W310x226 | W310x253 | W310x313 | — | W310x313 |
| 5 | W310x226 | W310x226 | W310x226 | — | W310x226 |
| 6 | W310x226 | W310x226 | W310x226 | — | W310x226 |

Floor framing (bare sections; composite factors per the rules above; gravity-line ends on shear tabs):

| floor | X girders | Y beams |
|---|---|---|
| 1 | W460x60 on A,B,D,E; W460x68 on C | W460x60 on 1,2,4,5; W460x68 on 3 |
| 2 | W460x60 on A,B,D,E; W460x68 on C | W460x60 on 1,2,4,5; W460x68 on 3 |
| 3 | W410x60 on A,B,D,E; W460x68 on C | W410x60 on 1,2,4,5; W460x68 on 3 |
| 4 | W410x60 on A,B,D,E; W460x68 on C | W410x60 on 1,2,4,5; W460x68 on 3 |
| 5 | W410x60 on A,B,D,E; W460x68 on C | W410x60 on 1,2,4,5; W460x68 on 3 |
| 6 | W360x39 on A,B,D,E; W460x68 on C | W360x39 on 1,2,4,5; W460x68 on 3 |

## MFC_65 - Type MD MRF, Winnipeg

- Lateral system: moment-frame lines: X frames on gridlines 3 (Y positions), Y frames on gridlines C (X positions); all other lines are gravity frames on shear tabs
- Bays: X 6.0-5.0-5.0-6.0 m, Y 6.0-5.0-5.0-6.0 m; N = 6
- C3 section: W310x97
- C3 checks: worst ULS eta 0.707 (C4 1.25D+1.4W+0.5L -Y; Cf 800 kN, Cr 3135 kN); gravity eta 0.312; fire-start eta 0.208
- Validation: T (s) {'Y': 1.631, 'R': 1.5042, 'X': 1.285}; K_NS 158.51 kN/mm (beta 0.242); P0 654 kN; EN fire peak 2544.5 kN at 59.0 min, > 180 min; drift X {'seis': 0.0008, 'B': 1.485, 'wind_h_over': 899}, Y {'seis': 0.0011, 'B': 1.35, 'wind_h_over': 507}

Columns:

| storey | corner | edge | interior | C3 (C-3) | above C3 |
|---|---|---|---|---|---|
| 1 | W310x202 | W310x226 | W310x283 | W310x97 | — |
| 2 | W310x202 | W310x226 | W310x283 | — | W310x143 |
| 3 | W310x202 | W310x202 | W310x226 | — | W310x226 |
| 4 | W310x202 | W310x202 | W310x226 | — | W310x226 |
| 5 | W310x202 | W310x202 | W310x202 | — | W310x202 |
| 6 | W310x202 | W310x202 | W310x202 | — | W310x202 |

Floor framing (bare sections; composite factors per the rules above; gravity-line ends on shear tabs):

| floor | X girders | Y beams |
|---|---|---|
| 1 | W460x61 on A,B,D,E; W460x67 on C | W460x61 on 1,2,4,5; W460x67 on 3 |
| 2 | W460x61 on A,B,D,E; W460x67 on C | W460x61 on 1,2,4,5; W460x67 on 3 |
| 3 | W410x60 on A,B,D,E; W460x67 on C | W410x60 on 1,2,4,5; W460x67 on 3 |
| 4 | W410x60 on A,B,D,E; W460x67 on C | W410x60 on 1,2,4,5; W460x67 on 3 |
| 5 | W410x60 on A,B,D,E; W460x67 on C | W410x60 on 1,2,4,5; W460x67 on 3 |
| 6 | W360x39 on A,B,D,E; W460x67 on C | W360x39 on 1,2,4,5; W460x67 on 3 |

## MW1_107 - Type MD MRF, Winnipeg

- Lateral system: moment-frame lines: X frames on gridlines 3 (Y positions), Y frames on gridlines C (X positions); all other lines are gravity frames on shear tabs
- Bays: X 6.0-6.0-6.0-6.0 m, Y 6.0-6.0-6.0-6.0 m; N = 6
- C3 section: W310x107 designed; test substitutes W310x97
- C3 checks: worst ULS eta 0.578 (C4 1.25D+1.4W+0.5L -Y; Cf 1201 kN, Cr 3473 kN); gravity eta 0.419; fire-start eta 0.284; checked as W310x97: eta 0.792 (C4 1.25D+1.4W+0.5L +Y)
- Validation: T (s) {'Y': 1.689, 'R': 1.5973, 'X': 1.3534}; K_NS 108.35 kN/mm (beta 0.166); P0 988 kN; EN fire peak 2455.1 kN at 61.0 min, > 180 min; drift X {'seis': 0.0009, 'B': 1.495, 'wind_h_over': 892}, Y {'seis': 0.0012, 'B': 1.381, 'wind_h_over': 510}

Columns:

| storey | corner | edge | interior | C3 (C-3) | above C3 |
|---|---|---|---|---|---|
| 1 | W310x253 | W310x342 | W310x375 | W310x107 | — |
| 2 | W310x253 | W310x342 | W310x375 | — | W310x158 |
| 3 | W310x253 | W310x283 | W310x342 | — | W310x342 |
| 4 | W310x253 | W310x283 | W310x342 | — | W310x342 |
| 5 | W310x253 | W310x253 | W310x253 | — | W310x253 |
| 6 | W310x253 | W310x253 | W310x253 | — | W310x253 |

Floor framing (bare sections; composite factors per the rules above; gravity-line ends on shear tabs):

| floor | X girders | Y beams |
|---|---|---|
| 1 | W360x101 on C; W360x79 on A,B,D,E | W360x101 on 3; W360x79 on 1,2,4,5 |
| 2 | W360x101 on C; W360x79 on A,B,D,E | W360x101 on 3; W360x79 on 1,2,4,5 |
| 3 | W360x101 on C; W410x60 on A,B,D,E | W360x101 on 3; W410x60 on 1,2,4,5 |
| 4 | W360x101 on C; W410x60 on A,B,D,E | W360x101 on 3; W410x60 on 1,2,4,5 |
| 5 | W360x101 on C; W410x60 on A,B,D,E | W360x101 on 3; W410x60 on 1,2,4,5 |
| 6 | W360x101 on C; W360x39 on A,B,D,E | W360x101 on 3; W360x39 on 1,2,4,5 |

## MW3_107 - Type MD MRF, Winnipeg

- Lateral system: moment-frame lines: X frames on gridlines 2,3,4 (Y positions), Y frames on gridlines B,C,D (X positions); all other lines are gravity frames on shear tabs
- Bays: X 6.0-6.0-6.0-6.0 m, Y 6.0-6.0-6.0-6.0 m; N = 6
- C3 section: W310x107 designed; test substitutes W310x97
- C3 checks: worst ULS eta 0.661 (C4 1.25D+1.4W+0.5L -Y; Cf 1294 kN, Cr 3473 kN); gravity eta 0.452; fire-start eta 0.307; checked as W310x97: eta 0.923 (C4 1.25D+1.4W+0.5L -Y)
- Validation: T (s) {'Y': 1.6626, 'R': 1.4615, 'X': 1.2175}; K_NS 86.85 kN/mm (beta 0.133); P0 1065 kN; EN fire peak 2357.2 kN at 64.0 min, > 180 min; drift X {'seis': 0.0008, 'B': 1.499, 'wind_h_over': 1056}, Y {'seis': 0.0011, 'B': 1.288, 'wind_h_over': 539}

Columns:

| storey | corner | edge | interior | C3 (C-3) | above C3 |
|---|---|---|---|---|---|
| 1 | W310x143 | W310x158 | W310x179 | W310x107 | — |
| 2 | W310x143 | W310x158 | W310x179 | — | W310x118 |
| 3 | W310x143 | W310x143 | W310x143 | — | W310x143 |
| 4 | W310x143 | W310x143 | W310x143 | — | W310x143 |
| 5 | W310x143 | W310x143 | W310x143 | — | W310x143 |
| 6 | W310x143 | W310x143 | W310x143 | — | W310x143 |

Floor framing (bare sections; composite factors per the rules above; gravity-line ends on shear tabs):

| floor | X girders | Y beams |
|---|---|---|
| 1 | W410x60 on A,E; W460x60 on B,C,D | W410x60 on 1,5; W460x60 on 2,3,4 |
| 2 | W410x60 on A,E; W460x60 on B,C,D | W410x60 on 1,5; W460x60 on 2,3,4 |
| 3 | W410x60 on A,E; W460x60 on B,C,D | W410x60 on 1,5; W460x60 on 2,3,4 |
| 4 | W410x60 on A,E; W460x60 on B,C,D | W410x60 on 1,5; W460x60 on 2,3,4 |
| 5 | W410x60 on A,E; W460x60 on B,C,D | W410x60 on 1,5; W460x60 on 2,3,4 |
| 6 | W360x39 on A,E; W460x60 on B,C,D | W360x39 on 1,5; W460x60 on 2,3,4 |

## MFV_107 - Type MD MRF, Vancouver

- Lateral system: every connection on every gridline is a moment connection (space frame)
- Bays: X 6.0-6.0-6.0-6.0 m, Y 6.0-6.0-6.0-6.0 m; N = 6
- RBS girders on the moment-frame lines
- C3 section: W310x107 designed; test substitutes W310x97
- C3 checks: worst ULS eta 0.965 (27.2.3.2 column stability (both axes); Cf 1084 kN, Cr 3473 kN); gravity eta 0.456; fire-start eta 0.31; checked as W310x97: eta 1.001 (27.2.3.2 column stability (both axes))
- Validation: T (s) {'Y': 1.2564, 'X': 0.9557, 'R': 0.8884}; K_NS 88.64 kN/mm (beta 0.135); P0 1077 kN; EN fire peak 2376.4 kN at 63.0 min, > 180 min; drift X {'seis': 0.0136, 'B': 1.276, 'wind_h_over': 1738}, Y {'seis': 0.0177, 'B': 1.168, 'wind_h_over': 980}

Columns:

| storey | corner | edge | interior | C3 (C-3) | above C3 |
|---|---|---|---|---|---|
| 1 | W310x179 | W310x226 | W310x253 | W310x107 | — |
| 2 | W310x179 | W310x226 | W310x253 | — | W310x454 |
| 3 | W310x179 | W310x226 | W310x253 | — | W310x253 |
| 4 | W310x179 | W310x226 | W310x253 | — | W310x253 |
| 5 | W310x179 | W310x253 | W310x313 | — | W310x313 |
| 6 | W310x179 | W310x253 | W310x313 | — | W310x313 |

Floor framing (bare sections; composite factors per the rules above; gravity-line ends on shear tabs):

| floor | X girders | Y beams |
|---|---|---|
| 1 | W360x79 on all lines | W360x79 on all lines |
| 2 | W360x79 on all lines | W360x79 on all lines |
| 3 | W360x79 on all lines | W360x79 on all lines |
| 4 | W360x79 on all lines | W360x79 on all lines |
| 5 | W360x79 on all lines | W360x79 on all lines |
| 6 | W360x45 on all lines | W360x45 on all lines |

## MV3_107 - finding only (NOT a valid design)

- Vancouver Type MD MRF with only gridlines B/C/D (1,2,3) as the SFRS: torsion and drift pass, but the three-frame layout concentrates the RBS girders’ probable moments on C3 from both axes at once and the fixed specimen column fails 27.2.3.2 at 1.05 (1.09 as W310x97). Not feasible; the Vancouver answer is all five gridlines = MFV_107.
- Converged: false; C3 eta 1.052 designed as W310x107 (27.2.3.2 column stability (both axes)), 1.087 as W310x97; B [1.507, 1.389]; seismic drift [0.0173, 0.0215]
- Sections at the last iteration: `refdesigns/out/design_MV3_107.json`. Do not build this one as a reference case.

# Masoud's moment-frame designs (S2 family, 6 storeys, 6 x 6 m bays, office)

## S2 - moment frame, conventional construction (Rd 1.5, Ro 1.3), check only, Winnipeg

- His as-built Winnipeg case: conventional construction (Rd 1.5, Ro 1.3), checked, not redesigned. No RBS. C3 = W310x97.
- Lateral system: every connection on every gridline is a moment connection (space frame)
- C3 = W310x97; gravity eta 0.529; fire-start load 1075 kN
- Validation: T (s) {'y': 1.681, 'x': 1.166}; K_NS 70.5 kN/mm (beta 0.108); P0 1075 kN; wind drift {'max': 0.00175, 'ratio': 571, 'limit': 'h/500', 'ok': True}; seismic drift {'x': {'ratio': 0.00075, 'limit': 0.025, 'ok': True}, 'y': {'ratio': 0.00094, 'limit': 0.025, 'ok': True}}; U2 seis {'x': 1.051, 'y': 1.103}

Columns:

| storey | corner | edge | interior | C3 (C-3) | above C3 |
|---|---|---|---|---|---|
| 1 | W310x118 | W310x118 | W310x118 | W310x97 | — |
| 2 | W310x118 | W310x118 | W310x118 | — | W310x118 |
| 3 | W310x97 | W310x97 | W310x97 | — | W310x97 |
| 4 | W310x97 | W310x97 | W310x97 | — | W310x97 |
| 5 | W310x97 | W310x97 | W310x97 | — | W310x97 |
| 6 | W310x97 | W310x97 | W310x97 | — | W310x97 |

Floor framing:

| floor | X girders | Y beams |
|---|---|---|
| 1 | W410x60 on all lines | W410x60 on all lines |
| 2 | W410x60 on all lines | W410x60 on all lines |
| 3 | W410x60 on all lines | W410x60 on all lines |
| 4 | W410x60 on all lines | W410x60 on all lines |
| 5 | W410x60 on all lines | W410x60 on all lines |
| 6 | W410x60 on all lines | W410x60 on all lines |

## S2E - Type LD MRF (CSA S16-24 27.4), C3 gridlines not part of the SFRS, Vancouver

- Vancouver, CSA S16-24 Type LD MRF (27.4, Rd 2.0 Ro 1.3): reviewed and reworked 2026-12-07 so C3 is not an SFRS column (its Class 3 flange is then acceptable). No RBS; Class 2 girders.
- Lateral system: SFRS excludes C3's gridlines: X frames only on Y-gridlines 1, 2, 4, 5 and Y frames only on X-gridlines A, B, D, E; the two lines through C3 (gridline C and 3) are gravity frames on shear tabs
- C3 = W310x97; gravity eta 0.444; fire-start load 902 kN
- Validation: T (s) {'y': 1.139, 'x': 0.752}; K_NS 124.2 kN/mm (beta 0.19); P0 902 kN; wind drift {'max': 0.000809, 'ratio': 1236, 'limit': 'h/500', 'ok': True}; seismic drift {'x': {'ratio': 0.01157, 'limit': 0.025, 'ok': True}, 'y': {'ratio': 0.01811, 'limit': 0.025, 'ok': True}}; U2 seis {'x': 1.035, 'y': 1.081}
- EN fire (linear spring): peak 2499.0 kN at 60.0 min, no failure in the run

Columns:

| storey | corner | edge | interior | C3 (C-3) | above C3 |
|---|---|---|---|---|---|
| 1 | W310x179 | W310x283 (except W310x226 at ['B1', 'B5', 'D1', 'D5']) | W310x283 (except W310x253 at ['C2', 'C4']) | W310x97 | — |
| 2 | W310x179 | W310x283 (except W310x226 at ['B1', 'B5', 'D1', 'D5']) | W310x283 (except W310x253 at ['C2', 'C4']) | — | W310x118 |
| 3 | W310x179 | W310x283 (except W310x226 at ['B1', 'B5', 'C1', 'C5', 'D1', 'D5']) | W310x283 (except W310x226 at ['C2', 'C4']) | — | W310x179 |
| 4 | W310x179 | W310x283 (except W310x226 at ['B1', 'B5', 'C1', 'C5', 'D1', 'D5']) | W310x283 (except W310x226 at ['C2', 'C4']) | — | W310x179 |
| 5 | W310x179 | W310x283 (except W310x179 at ['B1', 'B5', 'C1', 'C5', 'D1', 'D5']) | W310x283 (except W310x179 at ['C2', 'C4']) | — | W310x118 |
| 6 | W310x179 | W310x283 (except W310x179 at ['B1', 'B5', 'C1', 'C5', 'D1', 'D5']) | W310x283 (except W310x179 at ['C2', 'C4']) | — | W310x118 |

Floor framing:

| floor | X girders | Y beams |
|---|---|---|
| 1 | W530x101 on all lines | W460x74 on all lines |
| 2 | W530x101 on all lines | W460x74 on all lines |
| 3 | W530x101 on all lines | W460x74 on all lines |
| 4 | W530x101 on all lines | W460x74 on all lines |
| 5 | W410x60 on all lines | W410x60 on all lines |
| 6 | W410x60 on all lines | W410x60 on all lines |

## S2E_R - Type MD MRF (CSA S16 27.3), S2E revised: sections from designs.py, check only, Vancouver

- Vancouver, S2E revised as a Type MD MRF (27.3, Rd 3.5 Ro 1.5) with sections from the designs.py pipeline: RBS W360x79 girders, capacity-designed columns. C3 = W310x97 taken as Class 2 (project assumption; MFV_107 is the version that removes the assumption).
- Lateral system: every connection on every gridline is a moment connection (space frame)
- C3 = W310x97; gravity eta 0.5; fire-start load 1017 kN
- Validation: T (s) {'y': 1.234, 'x': 0.938}; K_NS 92.6 kN/mm (beta 0.142); P0 1017 kN; wind drift {'max': 0.000967, 'ratio': 1034, 'limit': 'h/500', 'ok': True}; seismic drift {'x': {'ratio': 0.01472, 'limit': 0.025, 'ok': True}, 'y': {'ratio': 0.01993, 'limit': 0.025, 'ok': True}}; U2 seis {'x': 1.095, 'y': 1.16}
- EN fire (linear spring): peak 2372.1 kN at 63.0 min, no failure in the run

Columns:

| storey | corner | edge | interior | C3 (C-3) | above C3 |
|---|---|---|---|---|---|
| 1 | W310x179 | W310x226 | W310x253 | W310x97 | — |
| 2 | W310x179 | W310x226 | W310x253 | — | W310x500 |
| 3 | W310x179 | W310x226 | W310x253 | — | W310x253 |
| 4 | W310x179 | W310x226 | W310x253 | — | W310x253 |
| 5 | W310x179 | W310x253 | W310x313 | — | W310x313 |
| 6 | W310x179 | W310x253 | W310x313 | — | W310x313 |

Floor framing:

| floor | X girders | Y beams |
|---|---|---|
| 1 | W360x79 on all lines | W360x79 on all lines |
| 2 | W360x79 on all lines | W360x79 on all lines |
| 3 | W360x79 on all lines | W360x79 on all lines |
| 4 | W360x79 on all lines | W360x79 on all lines |
| 5 | W360x79 on all lines | W360x79 on all lines |
| 6 | W360x79 on all lines | W360x79 on all lines |

# Rebuilding and verifying

1. Build nodes at gridline intersections x 3810 mm storeys; fix the bases; one rigid diaphragm per floor.
2. elasticBeamColumn for every member with CISC properties (data/cisc_shapes.json); composite girder I per
   the factors above; columns oriented by the 'repo' rule; W310x33 infills at bay thirds, pinned.
3. Release / spring the gravity-line beam ends (k_theta = 2 E I / L) per each design's lateral-system note.
4. Verify: (a) fundamental periods against T; (b) remove C3, apply a unit vertical load at its top node,
   check K_NS; (c) run D, L, S and the NBC load cases, check C3's P0 and the gravity/fire-start etas;
   (d) member end forces per unit case are in out/ambient_<key>.json elems[].f for spot checks.
5. The fire test interface is 1-DOF: the building reduces to the spring K_NS and the load P0 on the
   W310x97 specimen (EA/L = 654 kN/mm, L = 3759 mm).
