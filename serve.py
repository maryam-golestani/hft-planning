"""Local server for the HFT planning, with a Run models button.

Start:  double-click run_tool.bat   (or:  python serve.py)
It serves this folder at http://localhost:8765/hfp-tool-draft.html and opens it in your browser.
The models only run when you press "Run models" in the page. Nothing runs on start-up.
Stop the server by closing its window (or Ctrl+C).
"""
import http.server, json, os, subprocess, sys, threading, time, webbrowser, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8765
OPENSEES = {  # what -> scripts, in order ('FIRE' expands by section thermal analysis method)
    # lateral.py: NBC 2020 wind / seismic design of the braced buildings (sizes + storey forces), then ambient checks
    'ambient': [['lateral.py'], ['lateral.py', '--wind-only'], ['lateral.py', '--mf'], ['ambient.py', 'S01', 'S2', 'T01', 'T2', 'S1W', 'S1E', 'S1V', 'W1', 'W2', 'E1', 'E2', 'S2E'], ['sweep.py']],
    'fire': ['FIRE'],
    'all': [['lateral.py'], ['lateral.py', '--wind-only'], ['lateral.py', '--mf'], ['ambient.py', 'S01', 'S2', 'T01', 'T2', 'S1W', 'S1E', 'S1V', 'W1', 'W2', 'E1', 'E2', 'S2E'], ['sweep.py'], 'FIRE'],
    'export': [['export.py']],   # report, notebook, data and zip from the results on disk; runs no model
}
ENGINES = ('opensees', 'aster', 'both')
HEATS = ('en', 'ht', 'both')   # section thermal analysis: EN simplified, 2D heat transfer (heat.py), or both; fire is always ISO 834


def plan(what, engine, heat='en'):
    if what == 'export':
        return [['export.py']]
    steps = []
    if engine != 'aster':
        for st in OPENSEES[what]:
            if st != 'FIRE':
                steps.append(st); continue
            if heat in ('en', 'both'): steps.append(['fire.py', '--heat=en'])
            if heat in ('ht', 'both'): steps += [['heat.py'], ['fire.py', '--heat=ht']]
        if what in ('fire', 'all'):
            steps.append(['braced_c3.py', f'--heat={heat}'])   # numerical candidates: braced bays beside C3
    if engine in ('aster', 'both'):
        # Code_Aster checks (optional; not used for the new cases) the building model (stiffness, dead load); with heat transfer selected it also
        # solves the two specimen sections thermally (30-60 min) to check heat.py
        steps.append(['run_aster_all.py'] + (['--heat'] if heat in ('ht', 'both') else []))
    if heat in ('ht', 'both') or engine in ('aster', 'both'):
        steps.append(['compare_heat.py'])
    return steps


NOISE = ('Integrator', 'WARNING analysis', 'Process 0 Terminating', 'CTestNormDispIncr', 'NewtonRaphson::', 'StaticAnalysis::',
         'analyze failed', 'iterations  current Norm', 'Steel01Th')
state = {'running': False, 'what': None, 'log': [], 'ok': None, 'started': None, 'ended': None}
lock = threading.Lock()


def log(line):
    with lock:
        state['log'].append(line.rstrip('\n'))
        del state['log'][:-400]


def worker(what, engine, heat):
    ok = True
    for args in plan(what, engine, heat) + ([] if what == 'export' else [['make_datajs.py']]):
        log(f'>>> python {" ".join(args)}')
        t0 = time.time()
        p = subprocess.Popen([sys.executable, '-u'] + args, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in p.stdout:
            if any(x in line for x in NOISE):
                continue  # OpenSees solver chatter (step cut-backs while the column buckles); results lines are kept
            log(line)
        p.wait()
        log(f'<<< {args[0]} finished in {time.time() - t0:.0f} s, exit code {p.returncode}')
        if p.returncode != 0:
            ok = False
            break
    with lock:
        state.update(running=False, ok=ok, ended=time.time())


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=HERE, **k)

    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json'); self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def do_GET(self):
        if self.path.startswith('/api/status'):
            with lock:
                return self.send_json(dict(state, log=state['log'][-120:], steps=list(OPENSEES), engines=list(ENGINES), python=sys.version.split()[0], exe=sys.executable))
        return super().do_GET()

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        if u.path != '/api/run':
            return self.send_json({'error': 'not found'}, 404)
        q = urllib.parse.parse_qs(u.query)
        what, engine, heat = q.get('what', ['all'])[0], q.get('engine', ['opensees'])[0], q.get('heat', ['en'])[0]
        if what not in OPENSEES or engine not in ENGINES or heat not in HEATS:
            return self.send_json({'error': 'unknown run ' + what + ' / ' + engine}, 400)
        with lock:
            if state['running']:
                return self.send_json({'error': 'a run is already going'}, 409)
            state.update(running=True, what=what + ', ' + engine + ', section thermal analysis ' + heat, log=[], ok=None, started=time.time(), ended=None)
        threading.Thread(target=worker, args=(what, engine, heat), daemon=True).start()
        return self.send_json({'started': what})


if __name__ == '__main__':
    try:
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H)
    except OSError:
        sys.exit(f'Port {PORT} is already in use: an older run_tool window is still open. Close it (or end its python.exe in Task Manager) and start again.')
    url = f'http://localhost:{PORT}/hfp-tool-draft.html'
    print('Python', sys.version.split()[0], 'at', sys.executable)
    print('HFT planning at', url, '- close this window to stop.')
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    srv.serve_forever()
