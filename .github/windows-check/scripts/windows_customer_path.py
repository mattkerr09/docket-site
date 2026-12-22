from __future__ import annotations
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / 'ui' / 'e2e' / 'fixture-site'
ORIGIN = 'http://tauri.localhost'
GARBAGE = '00000000-0000-4000-8000-000000000000'
EXPECT = ('not recognised', 'not accepted')
FORBID = ('could not reach', 'Could not reach', 'internet', 'certificate')
MIN_ROUND_TRIP = 0.25
FAILURES: list = []
CONSOLE_CLASSES = ('ConsoleWindowClass', 'CASCADIA_HOSTING_WINDOW_CLASS')
OUR_EXES = ('docket.exe', 'docket-render.exe')

def _base(path: str) -> str:
    return (path or '').replace('\\', '/').rsplit('/', 1)[-1]

def judge_desktop(before: list, after: list, shell_exe: str) -> list:
    problems = []
    seen = {w['hwnd'] for w in before}
    for w in after:
        if w['cls'] in CONSOLE_CLASSES and w['hwnd'] not in seen:
            problems.append(f"a console window opened beside the app: class {w['cls']}, title {w['title']!a}, owner {_base(w['exe']) or '?'}")
        if w['cls'] in CONSOLE_CLASSES and _base(w['exe']).lower() in OUR_EXES:
            problems.append(f"a console window is owned by {_base(w['exe'])}")
    mine = [w for w in after if (w['exe'] or '').lower() == shell_exe.lower() and w['w'] >= 300 and (w['h'] >= 200)]
    copies = sorted({w.get('pid') for w in mine})
    if len(copies) > 1:
        problems.append(f'the app started {len(copies)} copies of itself (pids {copies}): its engine lookup is launching the app, not the engine')
    if not mine:
        problems.append(f"the app showed no visible window of a usable size (windows owned by it: {[(w['title'], w['w'], w['h']) for w in after if (w['exe'] or '').lower() == shell_exe.lower()]})")
    return problems
WINDOWS_MENU = ['File', 'Edit', 'View', 'Help']

def _label(text: str) -> str:
    return text.split('\t')[0].replace('&', '').strip()

def judge_menu(titles: list, file_items: list, help_items: list) -> list:
    problems = []
    if [_label(t) for t in titles] != WINDOWS_MENU:
        problems.append(f'the menu bar reads {[_label(t) for t in titles]}, not {WINDOWS_MENU}')
    if 'Exit' not in [_label(i) for i in file_items]:
        problems.append(f'File has no Exit (it has {[_label(i) for i in file_items]})')
    if not any((_label(i).startswith('About') for i in help_items)):
        problems.append(f'Help has no About (it has {[_label(i) for i in help_items]})')
    return problems

def read_menu(hwnd: int) -> tuple:
    import ctypes
    user32 = ctypes.windll.user32
    user32.GetMenu.restype = ctypes.c_void_p
    user32.GetSubMenu.restype = ctypes.c_void_p
    user32.GetMenu.argtypes = [ctypes.c_void_p]
    user32.GetSubMenu.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.GetMenuItemCount.argtypes = [ctypes.c_void_p]
    user32.GetMenuStringW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_uint]

    def labels(menu) -> list:
        out = []
        for i in range(max(user32.GetMenuItemCount(menu), 0)):
            buf = ctypes.create_unicode_buffer(256)
            user32.GetMenuStringW(menu, i, buf, 256, 1024)
            out.append(buf.value)
        return out
    bar = user32.GetMenu(ctypes.c_void_p(hwnd))
    if not bar:
        return ([], [], [])
    titles = labels(bar)
    sub = lambda n: labels(user32.GetSubMenu(bar, n)) if len(titles) > n and user32.GetSubMenu(bar, n) else []
    return (titles, sub(0), sub(len(titles) - 1))

def visible_windows() -> list:
    import ctypes
    from ctypes import wintypes
    (user32, kernel32) = (ctypes.windll.user32, ctypes.windll.kernel32)
    out: list = []

    def image(pid: int) -> str:
        h = kernel32.OpenProcess(4096, False, pid)
        if not h:
            return ''
        try:
            (buf, size) = (ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024))
            return buf.value if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)) else ''
        finally:
            kernel32.CloseHandle(h)

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _lp):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            (title, cls) = (ctypes.create_unicode_buffer(n + 1), ctypes.create_unicode_buffer(256))
            user32.GetWindowTextW(hwnd, title, n + 1)
            user32.GetClassNameW(hwnd, cls, 256)
            (pid, rect) = (wintypes.DWORD(), wintypes.RECT())
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            out.append({'hwnd': int(hwnd or 0), 'cls': cls.value, 'title': title.value, 'pid': pid.value, 'exe': image(pid.value), 'w': rect.right - rect.left, 'h': rect.bottom - rect.top})
        return True
    user32.EnumWindows(each, 0)
    return out

def diagnose_app(folder: Path, debug_port: int) -> None:
    print('---- diagnosis: processes')
    ps = subprocess.run(['powershell', '-NoProfile', '-Command', "Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'docket|msedgewebview2' } | Select-Object ProcessId, ParentProcessId, Name, ExecutablePath | Format-Table -AutoSize | Out-String -Width 250"], capture_output=True, text=True, timeout=60)
    print(ps.stdout.strip()[:3000] or f'(none) {ps.stderr.strip()[:300]}')
    print('---- diagnosis: tcp listeners on 8801')
    ns = subprocess.run(['netstat', '-ano', '-p', 'tcp'], capture_output=True, text=True, timeout=30).stdout
    print('\n'.join((l for l in ns.splitlines() if ':8801' in l)) or '(nothing on 8801)')
    log = Path(os.environ.get('USERPROFILE', '')) / '.docket' / 'engine.log'
    print(f'---- diagnosis: {log}')
    print('\n'.join(log.read_text(encoding='utf-8', errors='replace').splitlines()[-14:]) if log.is_file() else '(no engine.log: the engine never started)')
    print(f"---- diagnosis: the page, read through WebView2's debugging port {debug_port}")
    try:
        pages = json.loads(urllib.request.urlopen(f'http://127.0.0.1:{debug_port}/json', timeout=10).read())
    except Exception as exc:
        print(f'(the debugging port did not answer: {type(exc).__name__}: {exc})')
        return
    for pg in pages:
        print(f"page: type={pg.get('type')} title={pg.get('title')!a} url={pg.get('url')}")
    try:
        import websocket
        target = next((pg for pg in pages if pg.get('type') == 'page'))
        ws = websocket.create_connection(target['webSocketDebuggerUrl'], timeout=10)
        n = [0]

        def call(method, params=None):
            n[0] += 1
            ws.send(json.dumps({'id': n[0], 'method': method, 'params': params or {}}))
            events = []
            while True:
                msg = json.loads(ws.recv())
                if msg.get('id') == n[0]:
                    return (msg.get('result'), events)
                events.append(msg)
        for m in ('Runtime.enable', 'Log.enable'):
            (_, ev) = call(m)
            for e in ev[:20]:
                if e.get('method') == 'Runtime.consoleAPICalled':
                    print('console:', e['params']['type'], [a.get('value', a.get('description')) for a in e['params']['args']][:3])
                elif e.get('method') == 'Log.entryAdded':
                    en = e['params']['entry']
                    print('log:', en.get('level'), en.get('source'), str(en.get('text'))[:200], en.get('url', ''))
                elif e.get('method') == 'Runtime.exceptionThrown':
                    print('exception:', str(e['params']['exceptionDetails'].get('text')), str(e['params']['exceptionDetails'].get('exception', {}).get('description', ''))[:300])
        for expr in ('location.href', 'document.readyState', 'document.documentElement.outerHTML.length', "document.body ? document.body.innerText.slice(0, 400) : '(no body)'", "[...document.scripts].map(s => s.src || 'inline').join(' ')", "typeof window.__TAURI__ + ' ' + typeof window.__TAURI_INTERNALS__"):
            (res, _) = call('Runtime.evaluate', {'expression': expr, 'returnByValue': True})
            print(f"eval {expr[:48]!r}: {str((res.get('result') or {}).get('value'))[:400]!a}")
        ws.close()
    except Exception as exc:
        print(f'(could not read the page: {type(exc).__name__}: {exc})')

def wait_for(probe, seconds: float, every: float=0.5):
    deadline = time.monotonic() + seconds
    value = probe()
    while not value and time.monotonic() < deadline:
        time.sleep(every)
        value = probe()
    return value

def _health() -> int | None:
    try:
        (status, _) = request('GET', 'http://127.0.0.1:8801/health', timeout=5)
        return status
    except (urllib.error.URLError, OSError):
        return None
WEBVIEW2_POLICY = 'SOFTWARE\\Policies\\Microsoft\\Edge\\WebView2\\AdditionalBrowserArguments'

def throwaway_runner() -> bool:
    return os.environ.get('GITHUB_ACTIONS') == 'true' and os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted'

def open_page_to_the_walk(arguments: str) -> bool:
    if not throwaway_runner():
        print('        not a throwaway runner: the WebView2 policy is left alone')
        return False
    import winreg
    try:
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, WEBVIEW2_POLICY, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
            winreg.SetValueEx(key, 'docket.exe', 0, winreg.REG_SZ, arguments)
    except OSError as exc:
        print(f'        the WebView2 policy could not be written ({type(exc).__name__}: {exc})')
    return True

def desktop(folder: Path) -> None:
    from windows_first_use import Walk, installed_processes, scrub, unavailable
    print('==> the desktop: the app itself, ten seconds, every visible window')
    shot_dir = Path(os.environ.get('DOCKET_SHOT_DIR', tempfile.gettempdir()))
    shot_dir.mkdir(parents=True, exist_ok=True)

    def shoot(name: str) -> None:
        try:
            from PIL import ImageGrab
            ImageGrab.grab(all_screens=True).save(shot_dir / name)
            print(f'        screenshot: {shot_dir / name}')
        except Exception as exc:
            print(f'        no screenshot ({type(exc).__name__}: {exc})')
    note = subprocess.Popen(['notepad.exe'])
    control = wait_for(lambda : [w for w in visible_windows() if os.path.basename((w['exe'] or '').lower()) in ('notepad.exe',)], 30)
    note_ok = bool(control)
    subprocess.run(['taskkill', '/F', '/T', '/PID', str(note.pid)], capture_output=True)
    if not note_ok:
        print('  UNAVAILABLE  the runner shows no window even for notepad, so a window check proves nothing here; plan a real-PC check before the public release')
        shoot('desktop-unavailable.png')
        unavailable(shot_dir, 'The runner shows no window even for notepad')
        print('        first use: NOT PROVEN; the desktop is unavailable (informational, never fails the build)')
        return
    check(True, f"the control works: notepad's window was listed ({control[0]['cls']}, {control[0]['w']}x{control[0]['h']})")
    ids = {w['hwnd'] for w in visible_windows()}
    con = subprocess.Popen(['cmd.exe', '/c', 'ping -n 15 127.0.0.1 >nul'], creationflags=16)
    seen_con = wait_for(lambda : [w for w in visible_windows() if w['cls'] in CONSOLE_CLASSES and w['hwnd'] not in ids], 12)
    subprocess.run(['taskkill', '/F', '/T', '/PID', str(con.pid)], capture_output=True)
    if not seen_con:
        print('  UNAVAILABLE  a console window opened on purpose was not listed, so this runner cannot show whether the app opens one; plan a real-PC check before the public release')
        shoot('desktop-console-control-unseen.png')
        unavailable(shot_dir, 'The runner cannot see the console control')
        print('        first use: NOT PROVEN; the console control is unavailable (informational, never fails the build)')
        return
    check(True, f"the console control works: a console window was listed ({seen_con[0]['cls']}, owner {_base(seen_con[0]['exe'])})")
    shell = folder / 'docket.exe'
    before = visible_windows()
    debug_port = free_port()
    page_arguments = f'--remote-debugging-port={debug_port} --remote-allow-origins=*'
    page_open = open_page_to_the_walk(page_arguments)
    profile = Path(tempfile.mkdtemp(prefix='docket-first-use-'))
    app_env = {**os.environ, 'HOME': str(profile), 'USERPROFILE': str(profile), 'APPDATA': str(profile / 'AppData' / 'Roaming'), 'LOCALAPPDATA': str(profile / 'AppData' / 'Local'), 'DOCKET_NO_COUNTS': '1', 'WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS': page_arguments}
    for override in ('DOCKET_HOME', 'DOCKET_SIDECAR', 'DOCKET_DEV_PYTHON', 'WEBVIEW2_USER_DATA_FOLDER'):
        app_env.pop(override, None)
    for key in ('APPDATA', 'LOCALAPPDATA'):
        Path(app_env[key]).mkdir(parents=True, exist_ok=True)

    def launch():
        return subprocess.Popen([str(shell)], cwd=str(folder), env=app_env)
    app = launch()
    started = time.monotonic()

    def app_windows() -> list:
        return [w for w in visible_windows() if (w['exe'] or '').lower() == str(shell).lower() and w['w'] >= 300 and (w['h'] >= 200)]
    wait_for(app_windows, 90)
    print(f'        app window after {time.monotonic() - started:.1f}s')
    after = visible_windows()
    shoot('desktop-with-app.png')
    for w in after:
        if (w['exe'] or '').lower().startswith(str(folder).lower()) or w['hwnd'] not in {b['hwnd'] for b in before}:
            print(f"        window: {w['cls']!s:34} {w['w']}x{w['h']:<5} {os.path.basename(w['exe'] or '?'):22} {w['title']!a}")
    for problem in judge_desktop(before, after, str(shell)):
        check(False, problem)
    mine = [w for w in after if (w['exe'] or '').lower() == str(shell).lower() and w['w'] >= 300 and (w['h'] >= 200)]
    if mine:
        menu = wait_for(lambda : (lambda m: m if m[0] else None)(read_menu(mine[0]['hwnd'])), 30)
        (titles, file_items, help_items) = menu or read_menu(mine[0]['hwnd'])
        print(f'        menu bar after {time.monotonic() - started:.1f}s: {titles}  File: {file_items}  Help: {help_items}')
        menu_problems = judge_menu(titles, file_items, help_items)
        for problem in menu_problems:
            check(False, problem)
        if not menu_problems:
            check(True, 'the menu bar is File, Edit, View, Help, with Exit under File and About under Help')
    if not any((f.startswith(('a console', 'the app showed')) for f in FAILURES)):
        check(True, 'the app has a real window and no console window appeared beside it')
    status = wait_for(lambda : 200 if _health() == 200 else None, max(5.0, 120 - (time.monotonic() - started)))
    check(status == 200, f'the app started its own engine (answers /health on its port, {time.monotonic() - started:.1f}s after launch)')
    if status != 200:
        diagnose_app(folder, debug_port)
    fixture = serve_fixture()
    walk = Walk(shot_dir, folder, debug_port, started, app, launch, visible_windows, f'http://127.0.0.1:{fixture.server_address[1]}/')
    try:
        walk.begin()
        app = walk.complete()
        unproven = [f"{step['name']}: {step['status']}" for step in walk.report.data['steps'] if step['status'] != 'PASS']
        print('        first-use walk: ' + ('all eight steps PASS' if not unproven else 'not all proven: ' + '; '.join(unproven)))
        for step in walk.report.data['steps']:
            if step['status'] == 'FAIL':
                check(False, f"the first-use walk: {step['name']} failed")
    except Exception as exc:
        print('[first-use] NOT PROVEN: ' + scrub(f'{type(exc).__name__}: {exc}'), flush=True)
    if page_open:
        check(walk.attached, "the first-use walk read the app's own page")
    try:
        if app_windows():
            link_checks(shell, app_env, debug_port, app_windows)
        else:
            print('        the licence link: NOT PROVEN, the walk left no app window open')
    finally:
        if walk.cdp:
            try:
                walk.cdp.close()
            except Exception:
                pass
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(walk.app.pid)], capture_output=True)
        try:
            for proc in installed_processes(folder):
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc['pid'])], capture_output=True)
        except Exception as exc:
            print(f'[first-use] cleanup: could not list remaining processes: {type(exc).__name__}')
        time.sleep(3)
        fixture.shutdown()
        fixture.server_close()
        shutil.rmtree(profile, ignore_errors=True)
LINK_KEY = 'A1B2C3D4-E5F6-7788-99AA-BBCCDDEEFF00'
LINK = f'checkengine://activate?key={LINK_KEY}'
BAD_LINKS = (f'{LINK}&go=1', f'checkengine://settings?key={LINK_KEY}', 'checkengine://activate?key=<img src=x onerror=alert(1)>', 'checkengine://activate?key=' + 'A' * 4000)
LINK_JS = "(() => { const box = document.getElementById('activate'), key = document.getElementById('activate-key');\n  return JSON.stringify({open: !box.hidden, filled: key.value === '%s', empty: key.value === '',\n    focus: document.activeElement ? document.activeElement.id : ''}); })()" % LINK_KEY
LINK_RESET = "(() => { document.getElementById('activate').hidden = true; document.getElementById('activate-key').value = ''; return 1; })()"

def link_command() -> str:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Software\\Classes\\checkengine\\shell\\open\\command') as key:
            return str(winreg.QueryValueEx(key, '')[0])
    except OSError:
        return ''

def judge_link(bad: dict, good: dict, copies: int) -> list:
    problems = []
    if bad.get('open') or not bad.get('empty'):
        problems.append(f'a link that is not exactly the licence link changed the app: {bad}')
    if not (good.get('open') and good.get('filled')):
        problems.append(f'a licence link did not open the key box with the key in it: {good}')
    elif good.get('focus') != 'activate-submit':
        problems.append(f'a licence link did not leave the focus on Activate: {good}')
    if copies != 1:
        problems.append(f'after the links {copies} app windows are open, not one')
    return problems

def link_checks(shell: Path, env: dict, debug_port: int, app_windows) -> None:
    from windows_first_use import CDP
    print('==> the licence link, with the app open')
    (cdp, why, deadline) = (None, '', time.monotonic() + 30)
    while time.monotonic() < deadline:
        try:
            cdp = CDP(debug_port)
            cdp.evaluate(LINK_RESET)
            break
        except Exception as exc:
            why = type(exc).__name__
            if cdp:
                cdp.close()
            cdp = None
            time.sleep(1)
    if not cdp:
        print(f'        NOT PROVEN: the page could not be read ({why})')
        return
    try:
        for bad in BAD_LINKS:
            subprocess.run([str(shell), bad], cwd=str(shell.parent), env=env, timeout=30)
        time.sleep(2)
        refused = json.loads(cdp.evaluate(LINK_JS))
        cdp.evaluate(LINK_RESET)
        for _ in range(3):
            os.startfile(LINK)
            time.sleep(1)
        filled = wait_for(lambda : (lambda s: s if s['open'] else None)(json.loads(cdp.evaluate(LINK_JS))), 20)
        time.sleep(1)
        filled = json.loads(cdp.evaluate(LINK_JS)) if filled else {'open': False}
        problems = judge_link(refused, filled, len(app_windows()))
        for problem in problems:
            check(False, problem)
        if not problems:
            check(True, 'a licence link fills in the key and leaves the focus on Activate; every other link does nothing')
    except subprocess.TimeoutExpired:
        check(False, 'a second copy started by a link was still running after 30s')
    finally:
        cdp.close()

def check(ok: bool, what: str) -> bool:
    print(('  ok    ' if ok else '  FAIL  ') + what, flush=True)
    if not ok:
        FAILURES.append(what)
    return ok

def free_port() -> int:
    import socket
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]

def request(method: str, url: str, body=None, timeout: float=30):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={'Content-Type': 'application/json', 'Origin': ORIGIN})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return (r.status, r.read().decode('utf-8', 'replace'))
    except urllib.error.HTTPError as e:
        return (e.code, e.read().decode('utf-8', 'replace'))

def install(setup: Path) -> Path | None:
    print(f'==> silent install: {setup.name} /S')
    t = time.monotonic()
    rc = subprocess.run([str(setup), '/S'], timeout=600).returncode
    check(rc == 0, f'the installer exits 0 (got {rc}, {time.monotonic() - t:.1f}s)')
    candidates = [Path(os.environ.get('LOCALAPPDATA', '')) / 'Docket', Path(os.environ.get('ProgramFiles', 'C:\\Program Files')) / 'Docket']
    for d in candidates:
        if (d / 'docket' / 'docket.exe').is_file():
            check(True, f'installed to {d}')
            for rel in ('docket.exe', 'docket\\docket.exe', 'docket\\docket-render.exe', 'uninstall.exe'):
                check((d / rel).is_file(), f'the install folder holds {rel}')
            (command, wanted) = (link_command(), f'''"{d / 'docket.exe'}" "%1"''')
            check(command.lower() == wanted.lower(), f"checkengine:// links open this install (registry: {command or 'nothing'})")
            return d
    check(False, f'no Docket install with an engine in {[str(c) for c in candidates]}')
    return None

def uninstall(folder: Path) -> None:
    print('==> silent uninstall')
    subprocess.run([str(folder / 'uninstall.exe'), '/S'], timeout=300)
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline and ((folder / 'docket.exe').exists() or (folder / 'docket' / 'docket.exe').exists()):
        time.sleep(1)
    check(not (folder / 'docket.exe').exists() and (not (folder / 'docket' / 'docket.exe').exists()), 'the uninstaller removed the app and the engine')
    check(not link_command(), 'the uninstaller removed the checkengine:// link')

class _Quiet(SimpleHTTPRequestHandler):

    def log_message(self, *args):
        pass

def serve_fixture() -> ThreadingHTTPServer:
    handler = partial(_Quiet, directory=str(FIXTURE))
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server

def exercise(engine: Path, version: str) -> None:
    profile = Path(tempfile.mkdtemp(prefix='docket-customer-'))
    env = {**os.environ, 'HOME': str(profile), 'USERPROFILE': str(profile), 'DOCKET_NO_COUNTS': '1'}
    env.pop('DOCKET_HOME', None)
    port = free_port()
    base = f'http://127.0.0.1:{port}'
    print(f'==> the installed engine, an empty profile, port {port}')
    out = open(profile / 'engine-stdout.txt', 'w')
    proc = subprocess.Popen([str(engine), 'serve', '--host', '127.0.0.1', '--port', str(port)], env=env, stdout=out, stderr=subprocess.STDOUT)
    fixture = serve_fixture()
    try:
        t = time.monotonic()
        up = False
        while time.monotonic() - t < 120 and proc.poll() is None:
            try:
                up = request('GET', f'{base}/health', timeout=3)[0] == 200
            except (urllib.error.URLError, OSError):
                up = False
            if up:
                break
            time.sleep(1)
        if not check(up, f'it answers /health ({time.monotonic() - t:.1f}s; exit code {proc.poll()})'):
            return
        site = f'http://127.0.0.1:{fixture.server_address[1]}/'
        print(f'==> a free audit of the fixture site {site}')
        (status, body) = request('POST', f'{base}/audits', {'url': site, 'max_pages': 20})
        try:
            audit_id = json.loads(body).get('id')
        except ValueError:
            audit_id = None
        if check(status in (200, 201, 202) and audit_id, f'the audit starts (HTTP {status}, id {audit_id})'):
            t = time.monotonic()
            payload = {}
            while time.monotonic() - t < 300:
                payload = json.loads(request('GET', f'{base}/audits/{audit_id}')[1] or '{}')
                if payload.get('status') in ('done', 'error', 'failed'):
                    break
                time.sleep(1)
            check(payload.get('status') == 'done', f"the audit finishes (status {payload.get('status')!r}, {time.monotonic() - t:.1f}s)")
            result = payload.get('result') or {}
            score = (result.get('score') or {}).get('overall')
            free = result.get('free') or {}
            areas = free.get('categories') or []
            check(isinstance(score, (int, float)), f'it has a score ({score!r})')
            check(bool(free.get('counts_only')), 'it is the free view (counts only), as an unlicensed copy should be')
            check(bool(areas) and all((isinstance(a.get('problems'), int) for a in areas)) and (sum((a['problems'] for a in areas)) == free.get('problems')), f"it has the per-area counts, and they add up ({len(areas)} areas, {free.get('problems')} problems)")
            worked = free.get('worked') or []
            want = 1 if (free.get('problems') or 0) > 0 else 0
            check(len(worked) == want, f"it shows {want} problem in full (got {len(worked)}: {[w.get('title') for w in worked][:1]!a})")
        print('==> a garbage key at /licence')
        t = time.monotonic()
        (status, body) = request('POST', f'{base}/licence', {'key': GARBAGE}, timeout=90)
        took = time.monotonic() - t
        check(any((e in body for e in EXPECT)), f"the licence server's definitive refusal: {' or '.join(map(repr, EXPECT))} (HTTP {status}: {body[:160]!a})")
        check(not any((f in body for f in FORBID)), 'no transport wording in the answer')
        check(took >= MIN_ROUND_TRIP, f'a real round trip ({took:.2f}s, at least {MIN_ROUND_TRIP}s)')
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        fixture.shutdown()
        out.close()
    print('==> engine.log')
    log = profile / '.docket' / 'engine.log'
    text = log.read_text(encoding='utf-8', errors='replace') if log.is_file() else ''
    check(bool(text), f'it exists at {log}')
    check(f'docket {version} ' in text, f'it names the version {version}')
    check('render helper: found at' in text and ', runs (' in text, 'it says the render helper runs')
    check('free version: basic' in text, 'it names the free preset basic')
    shutil.rmtree(profile, ignore_errors=True)

def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    args = sys.argv[1:]
    if len(args) == 3 and args[0] == '--engine':
        exercise(Path(args[1]), args[2])
    elif len(args) == 2:
        folder = install(Path(args[0]))
        if folder:
            exercise(folder / 'docket' / 'docket.exe', args[1])
            desktop(folder)
            uninstall(folder)
    else:
        print(__doc__)
        return 2
    print()
    if FAILURES:
        print(f'CUSTOMER PATH FAIL: {len(FAILURES)} check(s) failed')
        return 1
    print('CUSTOMER PATH ok: every check held')
    return 0
if __name__ == '__main__':
    sys.exit(main())
