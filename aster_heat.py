"""Code_Aster cross-check of heat.py: same quarter sections, same cells, same material laws, ISO 834.
Writes aster/HT_<spec>.{mail,comm,export}; run_aster_all.py (or run_aster) runs them; compare_heat.py compares.
  steel : W310x97 in a 15.9 mm Type X board box, cavity as equivalent conductor
  glulam: 297 x 298 mm glulam, 15.9 mm Type X; boards removed at 40 min (second analysis on the timber
          alone, started from the 40 min temperature field)
Units m, s, W. Materials as tabulated enthalpy (THER_NL), radiation in deg C (Code_Aster adds 273.15).
    python aster_heat.py   -> aster/HT_steel.*, aster/HT_glulam.*
"""
import os
import numpy as np
import heat

TF = 40.0  # glulam board fall-off (min), same as heat.py
TMAX = float(os.environ.get('HT_TMAX', 180.0))


def tab(f, Tmax=1200.0):
    """k and volumetric enthalpy on a coarse grid (10 C) refined where the properties jump;
    enthalpy integrated on a 0.1 C grid so the latent peaks are exact."""
    Tf = np.arange(20.0, Tmax + 0.05, 0.1)
    kf, rc = f(Tf)
    kf = np.broadcast_to(kf, Tf.shape)
    Hf = np.concatenate([[0.0], np.cumsum(0.5 * (rc[1:] + rc[:-1]) * np.diff(Tf))])
    T = np.unique(np.round(np.concatenate([np.arange(20, Tmax + 1, 10.0), np.arange(90, 160, 1.0),
                                           np.arange(98, 122, 0.5), np.arange(700, 770, 1.0)]), 1))
    return T, np.interp(T, Tf, kf), np.interp(T, Tf, Hf)


def flist(name, xs, ys):
    v = ', '.join(f'{x:.3f}, {y:.7g}' for x, y in zip(xs, ys))
    return f"{name} = DEFI_FONCTION(NOM_PARA='TEMP', VALE=({v}), PROL_GAUCHE='LINEAIRE', PROL_DROITE='LINEAIRE')\n"


def write(spec, outdir='aster'):
    os.makedirs(outdir, exist_ok=True)
    # cells through the board: glulam uses 3 (5.3 mm) because the moisture front makes Code_Aster slow
    dx = 0.0159 / int(os.environ.get('HT_NB', 6 if spec == 'steel' else 3))
    m, nx, ny, X, Y = heat.build(spec, dx)
    nid = lambda i, j: f'N{i * 1000 + j}'   # Aster names are at most 8 characters
    used = set()
    quads = []
    for i in range(nx):
        for j in range(ny):
            if m[i, j]:
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                quads.append((f'Q{i * 1000 + j}', m[i, j], q)); used.update(q)
    L = ['TITRE', f' HFP heat {spec}', 'FINSF', '%', 'COOR_2D']
    for (i, j) in sorted(used):
        L.append(f' {nid(i, j)} {i * dx:.6f} {j * dx:.6f}')
    L += ['FINSF', '%', 'QUAD4']
    for name, _, q in quads:
        L.append(' ' + name + ' ' + ' '.join(nid(*p) for p in q))
    L += ['FINSF', '%', 'SEG2']
    # exposed edges: outer faces of the full section (x = nx, y = ny); and, for glulam, timber faces
    segs = {'EXPO': [], 'EXPT': []}
    for i in range(nx):
        for j in range(ny):
            if not m[i, j]:
                continue
            for (di, dj, a, b) in ((1, 0, (i + 1, j), (i + 1, j + 1)), (0, 1, (i + 1, j + 1), (i, j + 1))):
                ii, jj = i + di, j + dj
                nb = m[ii, jj] if ii < nx and jj < ny else 0
                if nb == 0:
                    segs['EXPO'].append((f'O{di}{i * 1000 + j}', a, b))
                if m[i, j] == 3 and nb == 2:
                    segs['EXPT'].append((f'T{di}{i * 1000 + j}', a, b))
    for g in segs:
        for name, a, b in segs[g]:
            L.append(f' {name} {nid(*a)} {nid(*b)}')
    L += ['FINSF', '%']
    MN = {1: 'STEEL', 2: 'GYPS', 3: 'TIMB', 4: 'CAV'}
    groups = {}
    for name, mid, _ in quads:
        groups.setdefault(MN[mid], []).append(name)
    for g in segs:
        if segs[g]:
            groups[g] = [s[0] for s in segs[g]]
    for g, ms in groups.items():
        L += ['GROUP_MA', ' ' + g] + [' ' + ' '.join(ms[k:k + 8]) for k in range(0, len(ms), 8)] + ['FINSF']
    # node groups: section axes (for char depth) and all steel nodes
    LX = [nid(i, 0) for i in range(nx + 1) if (i, 0) in used]
    LY = [nid(0, j) for j in range(ny + 1) if (0, j) in used]
    ng = {'LX': LX, 'LY': LY}
    if spec == 'steel':
        sn = sorted({p for name, mid, q in quads if mid == 1 for p in q})
        ng['STEELN'] = [nid(*p) for p in sn]
    for g, ns in ng.items():
        L += ['GROUP_NO', ' ' + g] + [' ' + ' '.join(ns[k:k + 8]) for k in range(0, len(ns), 8)] + ['FINSF']
    L += ['%', 'FIN']
    stem = f'{outdir}/HT_{spec}'
    open(stem + '.mail', 'w').write('\n'.join(L) + '\n')

    mats = {'STEEL': heat.steel, 'GYPS': heat.gypsum, 'TIMB': heat.timber, 'CAV': heat.cavity}
    C = ["DEBUT(LANG='EN')\n", "mesh = LIRE_MAILLAGE(FORMAT='ASTER', UNITE=20)\n"]
    present = [g for g in mats if g in groups]
    for g in present:
        T, k, H = tab(mats[g])
        C.append(flist(f'k_{g}', T, k)); C.append(flist(f'h_{g}', T, H))
        C.append(f"m_{g} = DEFI_MATERIAU(THER_NL=_F(LAMBDA=k_{g}, BETA=h_{g}))\n")
    iso = ', '.join(f'{t * 60:.0f}, {heat.iso834(t):.2f}' for t in np.arange(0, TMAX + 0.5, 0.5))
    C.append(f"fiso = DEFI_FONCTION(NOM_PARA='INST', VALE=({iso}), PROL_DROITE='LINEAIRE')\n")
    eps = 0.8  # gypsum and char (exposed faces are never bare steel here)
    C.append(f"""
mod1 = AFFE_MODELE(MAILLAGE=mesh, AFFE=_F(GROUP_MA=({', '.join(repr(g) for g in present)}, 'EXPO'{", 'EXPT'" if segs['EXPT'] else ''}), PHENOMENE='THERMIQUE', MODELISATION='PLAN_DIAG'))
mat1 = AFFE_MATERIAU(MAILLAGE=mesh, AFFE=({' '.join(f"_F(GROUP_MA='{g}', MATER=m_{g})," for g in present)}))
fh = DEFI_CONSTANTE(VALE=25.0)
ld1 = AFFE_CHAR_THER_F(MODELE=mod1, ECHANGE=_F(GROUP_MA='EXPO', COEF_H=fh, TEMP_EXT=fiso),
                       RAYONNEMENT=_F(GROUP_MA='EXPO', SIGMA=DEFI_CONSTANTE(VALE=5.67e-8), EPSILON=DEFI_CONSTANTE(VALE={eps}), TEMP_EXT=fiso))
""")
    t1 = TF * 60 if spec == 'glulam' else TMAX * 60
    C.append(f"""
L1 = DEFI_LIST_REEL(DEBUT=0.0, INTERVALLE=(_F(JUSQU_A=120.0, PAS=2.0), _F(JUSQU_A={t1:.1f}, PAS=10.0)))
A1 = DEFI_LIST_REEL(DEBUT=0.0, INTERVALLE=_F(JUSQU_A={t1:.1f}, PAS=60.0))
res1 = THER_NON_LINE(MODELE=mod1, CHAM_MATER=mat1, EXCIT=_F(CHARGE=ld1), ETAT_INIT=_F(VALE=20.0),
                     INCREMENT=_F(LIST_INST=L1), ARCHIVAGE=_F(LIST_INST=A1), CONVERGENCE=_F(ITER_GLOB_MAXI=50, RESI_GLOB_RELA=1e-5), RECH_LINEAIRE=_F(ITER_LINE_MAXI=10))
""")
    outs = [('res1', 'mod1')]
    if spec == 'glulam':
        C.append(f"""
mod2 = AFFE_MODELE(MAILLAGE=mesh, AFFE=_F(GROUP_MA=('TIMB', 'EXPT'), PHENOMENE='THERMIQUE', MODELISATION='PLAN_DIAG'))
mat2 = AFFE_MATERIAU(MAILLAGE=mesh, AFFE=_F(GROUP_MA='TIMB', MATER=m_TIMB))
ld2 = AFFE_CHAR_THER_F(MODELE=mod2, ECHANGE=_F(GROUP_MA='EXPT', COEF_H=fh, TEMP_EXT=fiso),
                       RAYONNEMENT=_F(GROUP_MA='EXPT', SIGMA=DEFI_CONSTANTE(VALE=5.67e-8), EPSILON=DEFI_CONSTANTE(VALE={eps}), TEMP_EXT=fiso))
t40 = CREA_CHAMP(OPERATION='EXTR', TYPE_CHAM='NOEU_TEMP_R', RESULTAT=res1, NOM_CHAM='TEMP', INST={t1:.1f})
t40b = CREA_CHAMP(OPERATION='ASSE', TYPE_CHAM='NOEU_TEMP_R', MODELE=mod2, ASSE=_F(GROUP_MA='TIMB', CHAM_GD=t40))
L2 = DEFI_LIST_REEL(DEBUT={t1:.1f}, INTERVALLE=(_F(JUSQU_A={t1 + 60:.1f}, PAS=2.0), _F(JUSQU_A={TMAX * 60:.1f}, PAS=10.0)))
A2 = DEFI_LIST_REEL(DEBUT={t1 + 60:.1f}, INTERVALLE=_F(JUSQU_A={TMAX * 60:.1f}, PAS=60.0))
res2 = THER_NON_LINE(MODELE=mod2, CHAM_MATER=mat2, EXCIT=_F(CHARGE=ld2), ETAT_INIT=_F(CHAM_NO=t40b),
                     INCREMENT=_F(LIST_INST=L2), ARCHIVAGE=_F(LIST_INST=A2), CONVERGENCE=_F(ITER_GLOB_MAXI=50, RESI_GLOB_RELA=1e-5), RECH_LINEAIRE=_F(ITER_LINE_MAXI=10))
""")
        outs.append(('res2', 'mod2'))
    for r, _ in outs:
        if spec == 'steel':
            C.append(f"tm_{r} = POST_RELEVE_T(ACTION=_F(OPERATION='MOYENNE_ARITH', INTITULE='TSTEEL', RESULTAT={r}, NOM_CHAM='TEMP', GROUP_NO='STEELN', NOM_CMP='TEMP'))\n")
            C.append(f"IMPR_TABLE(TABLE=tm_{r}, UNITE=31, NOM_PARA=('INST', 'MOYENNE'))\n")
        for g in ('LX', 'LY'):
            C.append(f"t{g}_{r} = POST_RELEVE_T(ACTION=_F(OPERATION='EXTRACTION', INTITULE='{g}', RESULTAT={r}, NOM_CHAM='TEMP', GROUP_NO='{g}', NOM_CMP='TEMP'))\n")
            C.append(f"IMPR_TABLE(TABLE=t{g}_{r}, UNITE=32, NOM_PARA=('INTITULE', 'INST', 'COOR_X', 'COOR_Y', 'TEMP'))\n")
    C.append("FIN()\n")
    open(stem + '.comm', 'w').write(''.join(C))
    st = os.path.basename(stem)
    open(stem + '.export', 'w').write(f"""P time_limit 30000
P memory_limit 4096
P ncpus 1
P mpi_nbcpu 1
F comm {st}.comm D 1
F mail {st}.mail D 20
F mess {st}.mess R 6
""" + (f"F libr {st}.tmean R 31\n" if spec == 'steel' else '') + f"F libr {st}.tline R 32\n")
    return stem


if __name__ == '__main__':
    for s in ('steel', 'glulam'):
        print('wrote', write(s), flush=True)
