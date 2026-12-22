from __future__ import annotations
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from windows_customer_path import FAILURES, check, free_port, install, request, uninstall
GOOGLE = 'www.googleapis.com'
SITE = 'https://checkengineseo.com/'
LINE = re.compile('Measured on this computer: [^"\\\\]+')
NUMBERS = ('largest paint', 'layout shift', 'blocking time', 'total size')

def google_is_blocked() -> bool:
    try:
        socket.create_connection((GOOGLE, 443), timeout=5).close()
    except OSError:
        return True
    return False

class WindowWatch:
    RENDERER = 'docket-render'

    def __init__(self) -> None:
        self.before = {w['id'] for w in self.look()[0] if w['on_screen']}
        (self.renderer_seen, self.appeared, self.took_keyboard) = (0, set(), set())
        self.done = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    @staticmethod
    def look() -> tuple:
        import ctypes
        from ctypes import wintypes
        user = ctypes.windll.user32
        (left, top, width, height) = (user.GetSystemMetrics(n) for n in (76, 77, 78, 79))
        found = []

        def title(handle) -> str:
            text = ctypes.create_unicode_buffer(200)
            user.GetWindowTextW(wintypes.HWND(handle), text, 200)
            return text.value

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def each(handle, _):
            if user.IsWindowVisible(handle):
                box = wintypes.RECT()
                user.GetWindowRect(handle, ctypes.byref(box))
                found.append({'id': handle, 'title': title(handle), 'on_screen': min(box.right, left + width) > max(box.left, left) and min(box.bottom, top + height) > max(box.top, top)})
            return True
        user.EnumWindows(each, 0)
        user.GetForegroundWindow.restype = wintypes.HWND
        return (found, title(user.GetForegroundWindow()))

    def run(self) -> None:
        while not self.done.wait(0.1):
            self.note(*self.look())

    def note(self, windows: list, front: str) -> None:
        self.renderer_seen += any((w['title'] == self.RENDERER for w in windows))
        self.appeared |= {w['title'] or '(no title)' for w in windows if w['on_screen'] and w['id'] not in self.before}
        if front == self.RENDERER:
            self.took_keyboard.add(front)

    def stop(self) -> None:
        self.done.set()
        self.thread.join(5)
        check(self.renderer_seen > 0, f"the renderer's window was seen while pages were measured ({self.renderer_seen} looks)")
        check(not self.appeared, f"no window came up on the screen {sorted(self.appeared) or ''}")
        check(not self.took_keyboard, "the renderer's window never had the keyboard")

def judge(line: str) -> tuple:
    measured = line.split(': ', 1)[1].split('. ')[0] if line else ''
    given = [name for name in NUMBERS if re.search(re.escape(name) + ' (at least )?\\d', measured)]
    if not line:
        return (['the report carries no speed number measured on this computer'], given)
    missing = [name for name in NUMBERS if name not in given]
    return ([f"the speed line gives no {', '.join(missing)}: {line}"] if missing else [], given)

def audit(base: str, private: bool) -> str:
    (status, body) = request('POST', f'{base}/audits', {'url': SITE, 'max_pages': 3, 'offline': private})
    audit_id = json.loads(body).get('id') if status in (200, 201, 202) else None
    deadline = time.monotonic() + 420
    while audit_id and time.monotonic() < deadline:
        text = request('GET', f'{base}/audits/{audit_id}')[1]
        state = json.loads(text or '{}').get('status')
        if state in ('done', 'error', 'failed'):
            return text if state == 'done' else ''
        time.sleep(2)
    return ''

def main() -> int:
    if len(sys.argv) != 3 or not all(sys.argv[1:]):
        print('usage: windows_speed_check.py SETUP.exe VERSION')
        return 2
    if not check(google_is_blocked(), f'{GOOGLE} cannot be reached from this PC'):
        return 1
    folder = install(Path(sys.argv[1]))
    if not folder:
        return 1
    profile = tempfile.mkdtemp(prefix='docket-speed-')
    env = {**os.environ, 'HOME': profile, 'USERPROFILE': profile, 'DOCKET_NO_COUNTS': '1'}
    env.pop('DOCKET_HOME', None)
    port = free_port()
    base = f'http://127.0.0.1:{port}'
    engine = subprocess.Popen([str(folder / 'docket' / 'docket.exe'), 'serve', '--host', '127.0.0.1', '--port', str(port)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        health = {}
        for _ in range(120):
            try:
                health = json.loads(request('GET', f'{base}/health', timeout=3)[1])
                break
            except (OSError, ValueError):
                time.sleep(1)
        check(health.get('version') == sys.argv[2], f"the installed engine is {sys.argv[2]} (it says {health.get('version')})")
        watch = WindowWatch()
        for private in (False, True):
            name = 'Keep it private' if private else "a new user's audit"
            started = time.monotonic()
            text = audit(base, private)
            if not check(bool(text), f'{name}: it finishes ({time.monotonic() - started:.0f}s)'):
                continue
            found = LINE.search(text)
            line = found.group(0) if found else ''
            (problems, given) = judge(line)
            check(not problems, f"{name}: {'; '.join(problems) or line}")
            print(f"        SPEED NUMBERS ({name}): {len(given)} of 4: {', '.join(given) or 'none'}")
        watch.stop()
    finally:
        engine.terminate()
        try:
            engine.wait(timeout=20)
        except subprocess.TimeoutExpired:
            engine.kill()
    uninstall(folder)
    print(f"SPEED {('FAIL' if FAILURES else 'ok')}: {len(FAILURES)} problem(s)")
    return 1 if FAILURES else 0
if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    sys.exit(main())
