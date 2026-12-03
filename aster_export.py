"""Write Code_Aster (17.x) mesh + command files for the same buildings, for cross-checking:
  case 'K' : C3 ground column removed, +1 kN upward at C3 top  -> axial stiffness K_sub
  case 'D' : full building under unfactored dead load          -> C3 axial force, total reaction
Horizontal DX/DY are restrained at all floor nodes (braced / rigid-diaphragm idealization).
Usage: python3 aster_export.py S01 S2 T01 T2   (files go to aster/<key>_<case>.*)
Run:   run_aster aster/<key>_<case>.export
"""
import os, sys, math
from model import build, SEC, E_S


def write(key, case, outdir='aster'):
    os.makedirs(outdir, exist_ok=True)
    removed = case == 'K'
    R = build(key, removed=removed, cases=None)
    import openseespy.opensees as ops
    tags = sorted(R.nodes)
    # drop diaphragm masters (not in R.nodes) automatically
    nm = {t: f'N{t}' for t in tags}
    L = ['TITRE', f' HFP {key} {case}', 'FINSF', '%', 'COOR_3D']
    for t in tags:
        x, y, z = R.nodes[t]; L.append(f' {nm[t]} {x:.3f} {y:.3f} {z:.3f}')
    L += ['FINSF', '%', 'SEG2']
    groups = {}; mid = 0
    for e in R.elems:
        mid += 1; name = f'M{mid}'
        L.append(f' {name} {nm[e["n1"]]} {nm[e["n2"]]}')
        g = ('BAR_' if e['kind'] in ('brace', 'wall') else 'POU_') + e['sec'].replace('.', 'p')
        groups.setdefault(g, []).append(name)
        if e['w'].get('D'):
            groups.setdefault('WD_%d' % round(e['w']['D'] * 1000), []).append(name)
    # springs: recover stiffness from OpenSees zeroLength materials is not exposed; rebuild from registry
    springs = []
    for et in R.springs:
        n1, n2 = ops.eleNodes(et)
        mid += 1; name = f'M{mid}'
        L.append(f' {name} {nm[n1]} {nm[n2]}')
        springs.append((name, et))
    L += ['FINSF', '%']
    # spring stiffness by element tag: read material moduli via eleResponse is not available, so store in R
    kids = {}
    for name, et in springs:
        k = R.kspring[et]
        kid = kids.setdefault(k, len(kids))
        groups.setdefault('DIS_%d' % kid, []).append(name)
    kinv = {v: k for k, v in kids.items()}
    for g, ms in groups.items():
        L.append('GROUP_MA'); L.append(f' {g}'); L += [' ' + ' '.join(ms[i:i + 8]) for i in range(0, len(ms), 8)]
        L.append('FINSF')
    L.append('%')
    base = [nm[t] for (i2, j, k), t in R.grid.items() if k == 0]
    floor = [nm[t] for t in tags if R.nodes[t][2] > 1.0]
    alln = [nm[t] for t in R.grid.values() if t in nm]
    for gname, lst in (('BASE', base), ('FLOORS', floor), ('C3TOP', [nm[R.c3]]), ('C3BASE', [nm[R.c3base]]), ('GRIDN', alln)):
        L.append('GROUP_NO'); L.append(' ' + gname); L += [' ' + ' '.join(lst[i:i + 8]) for i in range(0, len(lst), 8)]; L.append('FINSF')
    L += ['%', 'FIN']
    stem = f'{outdir}/{key}_{case}'
    open(stem + '.mail', 'w').write('\n'.join(L) + '\n')
    # command file
    pou = [g for g in groups if g.startswith('POU_')]; bar = [g for g in groups if g.startswith('BAR_')]; dis = [g for g in groups if g.startswith('DIS_')]
    C = ["DEBUT(LANG='EN')", "mesh = LIRE_MAILLAGE(FORMAT='ASTER', UNITE=20)",
         "model = AFFE_MODELE(MAILLAGE=mesh, AFFE=(",
         f"    _F(GROUP_MA={tuple(pou)!r}, PHENOMENE='MECANIQUE', MODELISATION='POU_D_E'),"]
    if bar: C.append(f"    _F(GROUP_MA={tuple(bar)!r}, PHENOMENE='MECANIQUE', MODELISATION='BARRE'),")
    if dis: C.append(f"    _F(GROUP_MA={tuple(dis)!r}, PHENOMENE='MECANIQUE', MODELISATION='DIS_TR'),")
    C.append("))")
    mats = {}
    for g in pou + bar:
        s = SEC[g[4:].replace('p', '.')] if g[4:].replace('p', '.') in SEC else SEC[g[4:]]
        E = s['E']; nu = (E / (2 * s.get('G', E / 2.6)) - 1) if 'G' in s else 0.3
        mats.setdefault((E, round(nu, 4)), []).append(g)
    C.append("mats = []")
    for i, ((E, nu), gs) in enumerate(mats.items()):
        nu = min(max(nu, -0.9), 0.49) if nu < 0.49 else 0.3
        C.append(f"mat{i} = DEFI_MATERIAU(ELAS=_F(E={E}, NU={nu}))")
    C.append("fmat = AFFE_MATERIAU(MAILLAGE=mesh, AFFE=(")
    for i, ((E, nu), gs) in enumerate(mats.items()):
        C.append(f"    _F(GROUP_MA={tuple(gs)!r}, MATER=mat{i}),")
    C.append("))")
    C.append("cara = AFFE_CARA_ELEM(MODELE=model,")
    C.append("  POUTRE=(")
    for g in pou:
        s = SEC[g[4:].replace('p', '.')] if g[4:].replace('p', '.') in SEC else SEC[g[4:]]
        C.append(f"    _F(GROUP_MA='{g}', SECTION='GENERALE', CARA=('A','IY','IZ','JX'), VALE=({s['A']:.6g},{s['Ix']:.6g},{s['Iy']:.6g},{s['J']:.6g})),")
    C.append("  ),")
    if bar:
        C.append("  BARRE=(")
        for g in bar:
            s = SEC[g[4:].replace('p', '.')]
            C.append(f"    _F(GROUP_MA='{g}', SECTION='GENERALE', CARA='A', VALE={s['A']}),")
        C.append("  ),")
    if dis:
        C.append("  DISCRET=(")
        for g in dis:
            k = kinv[int(g[4:])]
            C.append(f"    _F(GROUP_MA='{g}', CARA='K_TR_D_L', REPERE='GLOBAL', VALE=({','.join('%.6g' % v for v in k)})),")
        C.append("  ),")
    C.append(")")
    C.append("bc = AFFE_CHAR_MECA(MODELE=model, DDL_IMPO=(_F(GROUP_NO='BASE', LIAISON='ENCASTRE'), _F(GROUP_NO='FLOORS', DX=0.0, DY=0.0)))")
    if case == 'K':
        C.append("load = AFFE_CHAR_MECA(MODELE=model, FORCE_NODALE=_F(GROUP_NO='C3TOP', FZ=1000.0))")
    else:
        wd = [g for g in groups if g.startswith('WD_')]
        C.append("load = AFFE_CHAR_MECA(MODELE=model, FORCE_POUTRE=(")
        for g in wd:
            C.append(f"    _F(GROUP_MA='{g}', FZ={-int(g[3:]) / 1000.0}),")
        C.append("))")
    C.append("res = MECA_STATIQUE(MODELE=model, CHAM_MATER=fmat, CARA_ELEM=cara, EXCIT=(_F(CHARGE=bc), _F(CHARGE=load)))")
    C.append("res = CALC_CHAMP(reuse=res, RESULTAT=res, FORCE='REAC_NODA')")
    C.append("tab = POST_RELEVE_T(ACTION=(")
    C.append("  _F(OPERATION='EXTRACTION', INTITULE='C3TOP_DZ', RESULTAT=res, NOM_CHAM='DEPL', GROUP_NO='C3TOP', NOM_CMP='DZ'),")
    if case == 'D':
        C.append("  _F(OPERATION='EXTRACTION', INTITULE='C3BASE_RZ', RESULTAT=res, NOM_CHAM='REAC_NODA', GROUP_NO='C3BASE', NOM_CMP='DZ'),")
    C.append("  _F(OPERATION='EXTRACTION', INTITULE='BASE_SUM', RESULTAT=res, NOM_CHAM='REAC_NODA', GROUP_NO='BASE', RESULTANTE='DZ'),")
    C.append("))")
    C.append("IMPR_TABLE(TABLE=tab, UNITE=30, NOM_PARA=('INTITULE','DZ'))")
    if case == 'D':  # full displacement field at the grid nodes, for the graph comparison
        C.append("tabu = POST_RELEVE_T(ACTION=_F(OPERATION='EXTRACTION', INTITULE='GRID_U', RESULTAT=res, NOM_CHAM='DEPL', GROUP_NO='GRIDN', NOM_CMP=('DX','DY','DZ')))")
        C.append("IMPR_TABLE(TABLE=tabu, UNITE=31, NOM_PARA=('COOR_X','COOR_Y','COOR_Z','DX','DY','DZ'))")
    C.append("FIN()")
    open(stem + '.comm', 'w').write('\n'.join(C) + '\n')
    ab = os.path.abspath(stem)
    open(stem + '.export', 'w').write('\n'.join([
        'P time_limit 900', 'P memory_limit 4096', 'P ncpus 1', 'P mpi_nbcpu 1',
        f'F comm {os.path.basename(stem)}.comm D 1', f'F mail {os.path.basename(stem)}.mail D 20',
        f'F mess {os.path.basename(stem)}.mess R 6', f'F libr {os.path.basename(stem)}.table R 30']
        + ([f'F libr {os.path.basename(stem)}.disp R 31'] if case == 'D' else [])) + '\n')
    return stem


if __name__ == '__main__':
    for key in (sys.argv[1:] or ['S01', 'S2', 'T01', 'T2']):
        for case in ('K', 'D'):
            print(write(key, case))
