"""Code_Aster cross-check: export the four buildings (cases K and D), run them, compare with OpenSees.
Uses `run_aster` if it is on PATH (native or salome_meca install); otherwise Docker image simvia/code_aster:stable.
    python run_aster_all.py            (building checks)
    python run_aster_all.py --heat     (also the 2D heat transfer of both specimen sections, checks heat.py)
"""
import os, shutil, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__)); os.chdir(here)
import aster_export
keys = ['S01', 'S2', 'T01', 'T2']
for k in keys:
    for c in ('K', 'D'):
        print('exported', aster_export.write(k, c), flush=True)
os.chdir(os.path.join(here, 'aster'))
names = [f'{k}_{c}' for k in keys for c in ('K', 'D')]
HEAT = '--heat' in sys.argv
if HEAT:
    os.chdir(here)
    import aster_heat
    for s in ('steel', 'glulam'):
        print('exported', aster_heat.write(s), flush=True)
    os.chdir(os.path.join(here, 'aster'))
    names += ['HT_steel', 'HT_glulam']
def find_launcher():
    """run_aster on PATH, CODE_ASTER_BIN, or a salome_meca / code_aster Windows install (searched under folders named *salome* / *aster*)."""
    for n in ('run_aster', 'run_aster.bat', 'run_aster.cmd'):
        if shutil.which(n): return shutil.which(n)
    names = ('run_aster.bat', 'run_aster.cmd', 'run_aster.exe', 'run_aster')
    cb = os.environ.get('CODE_ASTER_BIN', '')
    for n in names:
        if cb and os.path.isfile(os.path.join(cb, n)): return os.path.join(cb, n)
    import glob
    for pat in (r'C:\SALOME-MECA\*\W64\CODE_ASTER_*\bin\run_aster.bat', r'C:\SALOME-MECA*\W64\CODE_ASTER_*\bin\run_aster.bat'):
        hits = sorted(glob.glob(pat), reverse=True)   # salome_meca Windows layout (e.g. 2025 -> CODE_ASTER_17.4)
        if hits: return hits[0]
    roots = [os.environ.get(v, '') for v in ('LOCALAPPDATA', 'APPDATA', 'ProgramFiles', 'ProgramFiles(x86)', 'ProgramData')]
    roots += [os.path.expanduser('~'), 'C:\\', 'D:\\']
    tops = []
    for r in roots:
        if r and os.path.isdir(r):
            try:
                tops += [os.path.join(r, d) for d in os.listdir(r) if 'salome' in d.lower() or 'aster' in d.lower()]
            except OSError:
                pass
    found = []
    for top in tops:
        base = top.count(os.sep)
        for dp, dns, fns in os.walk(top):
            if dp.count(os.sep) - base > 9:
                dns[:] = []; continue
            for n in names:
                if n in fns: found.append(os.path.join(dp, n))
    if found:
        found.sort(key=lambda p: (not p.lower().endswith(('.bat', '.cmd')), len(p)))
        print('Code_Aster launchers found:', *found, sep='\n  ', flush=True)
        return found[0]
    print('searched:', *tops, sep='\n  ', flush=True)
    return None


ra = find_launcher()
if ra: print('Code_Aster launcher:', ra, flush=True)
if ra:
    for n in names:
        print('run_aster', n, flush=True)
        r = subprocess.run([ra, n + '.export'], stdout=open(n + '.log', 'w'), stderr=subprocess.STDOUT)
        print('  exit', r.returncode, flush=True)
elif shutil.which('docker'):
    cmd = 'source /opt/activate.sh; for s in ' + ' '.join(names) + '; do echo run_aster $s; run_aster $s.export > $s.log 2>&1; done'
    print('using Docker image simvia/code_aster:stable', flush=True)
    r = subprocess.run(['docker', 'run', '--rm', '-v', os.getcwd() + ':/w', '-w', '/w', 'simvia/code_aster:stable', 'bash', '-lc', cmd])
    if r.returncode: sys.exit('Docker run failed (is Docker Desktop running?)')
else:
    sys.exit('Code_Aster not found. Install salome_meca 2025 (Windows) from open-simulation-center.org, or set CODE_ASTER_BIN to the folder holding run_aster.bat, or install Docker Desktop.')
os.chdir(here)
missing = [n for n in names if not os.path.exists(os.path.join('aster', n + ('.tline' if n.startswith('HT_') else '.table')))]
if missing: sys.exit('Code_Aster produced no result table for: ' + ', '.join(missing) + ' (see aster/*.log)')
r = subprocess.run([sys.executable, '-u', 'compare_aster.py'])
sys.exit(r.returncode)
