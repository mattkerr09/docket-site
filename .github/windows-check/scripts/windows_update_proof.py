from __future__ import annotations
import argparse
import datetime as dt
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0, str(Path(__file__).resolve().parent))
from release_names import installer_names, select_path
from windows_rename_verify import record_install
PUBLISHER_CN = 'Kerr & Company LLC'
HOST = 'docketseo.app'
FEED_URL = 'https://docketseo.app/updater.json'
# What an installed 1.3.178 or later asks first. A Windows-only release moves this file and not the shared one.
LIVE_HOST = 'checkengineseo.com'
LIVE_FEED_URL = f'https://{LIVE_HOST}/updater-windows.json'
FEED_USER_AGENT = 'check-engine-update-proof/1'
LIVE_ASSET_HOSTS = frozenset({'github.com'})
DIALOG_WAIT = 150
VERSION_WAIT = 300
RELAUNCH_WAIT = 120
HEALTH_TRIES = 40
FAILURES: list = []
CHECKS: list = []
REQUESTS: list = []

def check(ok: bool, what: str) -> bool:
    print(('  ok    ' if ok else '  FAIL  ') + what, flush=True)
    CHECKS.append({'what': what, 'ok': bool(ok)})
    if not ok:
        FAILURES.append(what)
    return ok

def hosts_path() -> Path:
    return Path(os.environ.get('SystemRoot', 'C:\\Windows')) / 'System32' / 'drivers' / 'etc' / 'hosts'

def hosts_maps(text: str, host: str) -> bool:
    host = host.lower()
    return any((host in line.split('#', 1)[0].lower().split()[1:] for line in text.splitlines()))

def read_feed(raw: bytes, to_version: str) -> dict:
    try:
        manifest = json.loads(raw)
    except ValueError as exc:
        raise ValueError('the feed is not JSON') from exc
    if not isinstance(manifest, dict):
        raise ValueError('the feed is not a JSON object')
    version = manifest.get('version')
    if version != to_version:
        offered = repr(version) if isinstance(version, str) else 'missing or invalid'
        raise ValueError(f'the feed version is {offered}, want {to_version}')
    platforms = manifest.get('platforms')
    windows = platforms.get('windows-x86_64') if isinstance(platforms, dict) else None
    if not isinstance(windows, dict):
        raise ValueError('the feed has no windows-x86_64 entry')
    (url, signature) = (windows.get('url'), windows.get('signature'))
    if not isinstance(url, str) or not url.strip():
        raise ValueError('the Windows installer URL is empty')
    if not isinstance(signature, str) or not signature.strip():
        raise ValueError('the Windows update signature is empty')
    try:
        asset = urlsplit(url)
    except ValueError as exc:
        raise ValueError('the Windows installer URL is invalid') from exc
    if asset.scheme != 'https':
        raise ValueError('the Windows installer URL must use HTTPS')
    if asset.hostname not in LIVE_ASSET_HOSTS:
        raise ValueError('the Windows installer URL must name github.com')
    return {'version': version, 'pub_date': manifest.get('pub_date'), 'url': url, 'signature': signature}

def fetch_feed(url: str=FEED_URL, opener=urllib.request.urlopen) -> bytes:
    request = urllib.request.Request(url, headers={'User-Agent': FEED_USER_AGENT})
    with opener(request, timeout=30) as response:
        return response.read()

def readback(**fields) -> dict:
    return {**fields, 'checks': list(CHECKS)}

def shot_directory() -> Path:
    folder = Path(os.environ.get('DOCKET_SHOT_DIR', tempfile.gettempdir()))
    folder.mkdir(parents=True, exist_ok=True)
    return folder

def write_readback(data: dict) -> Path:
    path = shot_directory() / 'readback.json'
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    return path

def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')

def ps(script: str, timeout: int=120) -> str:
    env = {k: v for (k, v) in os.environ.items() if k.upper() != 'PSMODULEPATH'}
    out = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', script], capture_output=True, text=True, timeout=timeout, env=env)
    return (out.stdout or '').strip() + ('\n' + out.stderr.strip() if out.returncode and out.stderr else '')

def signer(path: Path) -> tuple:
    status = ps(f"(Get-AuthenticodeSignature -LiteralPath '{path}').Status.ToString()").strip()
    subject = ps(f"(Get-AuthenticodeSignature -LiteralPath '{path}').SignerCertificate.Subject").strip()
    m = re.search('(?:^|,\\s*)CN=(?:"((?:[^"]|"")*)"|([^,]*))', subject)
    return (status, ((m.group(1) or '') + (m.group(2) or '')).strip() if m else '')

def file_version(path: Path) -> str:
    v = ps(f"(Get-Item -LiteralPath '{path}').VersionInfo.ProductVersion").strip()
    parts = v.split('.')
    return '.'.join(parts[:3]) if len(parts) == 4 and parts[3] == '0' else v

def shoot(name: str) -> None:
    shot_dir = shot_directory()
    try:
        from PIL import ImageGrab
        ImageGrab.grab(all_screens=True).save(shot_dir / name)
        print(f'        screenshot: {shot_dir / name}')
    except Exception as exc:
        print(f'        no screenshot ({type(exc).__name__}: {exc})')

def install(setup: Path) -> Path | None:
    rc = subprocess.run([str(setup), '/S'], timeout=600).returncode
    check(rc == 0, f'{setup.name} /S exits 0 (got {rc})')
    for d in (Path(os.environ.get('LOCALAPPDATA', '')) / 'Docket', Path(os.environ.get('ProgramFiles', 'C:\\Program Files')) / 'Docket'):
        if (d / 'docket.exe').is_file():
            return d
    check(False, 'no installed docket.exe in %LOCALAPPDATA%\\Docket or %ProgramFiles%\\Docket')
    return None

def make_tls(work: Path) -> tuple:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    now = dt.datetime.now(dt.timezone.utc)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Docket update-proof TEST CA (runner only)')])
    ca = x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name).public_key(ca_key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(minutes=5)).not_valid_after(now + dt.timedelta(days=1)).add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True).add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True, content_commitment=False, key_encipherment=False, data_encipherment=False, key_agreement=False, encipher_only=False, decipher_only=False), critical=True).sign(ca_key, hashes.SHA256())
    key = ec.generate_private_key(ec.SECP256R1())
    leaf = x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, HOST)])).issuer_name(ca_name).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(minutes=5)).not_valid_after(now + dt.timedelta(days=1)).add_extension(x509.SubjectAlternativeName([x509.DNSName(HOST)]), critical=False).add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False).add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True).sign(ca_key, hashes.SHA256())
    ca_der = work / 'test-ca.cer'
    ca_der.write_bytes(ca.public_bytes(serialization.Encoding.DER))
    (cert_pem, key_pem) = (work / 'server.pem', work / 'server.key')
    cert_pem.write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
    key_pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return (ca_der, cert_pem, key_pem)

def serve(cert: Path, key: Path, manifest: bytes, installer: Path) -> ThreadingHTTPServer:
    route = f'/updtest/{installer.name}'
    body = installer.read_bytes()

    class Handler(BaseHTTPRequestHandler):

        def _send(self, code: int, data: bytes, ctype: str, head_only: bool=False) -> None:
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            if not head_only:
                self.wfile.write(data)

        def do_GET(self) -> None:
            path = self.path.split('?', 1)[0]
            if path == '/updater.json':
                self._send(200, manifest, 'application/json')
            elif path == route:
                self._send(200, body, 'application/octet-stream')
            else:
                self._send(404, b'not served by the update-proof stand-in', 'text/plain')
            REQUESTS.append((path, self.headers.get('User-Agent', ''), 200 if path in ('/updater.json', route) else 404))

        def log_message(self, *args) -> None:
            pass
    httpd = ThreadingHTTPServer(('127.0.0.1', 443), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(str(cert), str(key))
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd
TDM_CLICK_BUTTON = 1024 + 102
ID_UPDATE = 1000
DIALOG_TITLE = 'Update available'
READ_DIALOG = "\nAdd-Type -AssemblyName UIAutomationClient\nAdd-Type -AssemblyName UIAutomationTypes\n$A = [System.Windows.Automation.AutomationElement]\n$titled = New-Object System.Windows.Automation.PropertyCondition($A::NameProperty, 'Update available')\n$dlg = $A::RootElement.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $titled)\nif ($dlg) {\n  $dlg.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition) |\n    ForEach-Object { $_.Current.Name } | Where-Object { $_ } | Select-Object -Unique -First 8\n}\n"

def find_dialog(app: Path) -> int:
    from windows_customer_path import visible_windows
    for w in visible_windows():
        if w['title'] == DIALOG_TITLE and os.path.basename((w['exe'] or '').lower()) == app.name.lower():
            return w['hwnd']
    return 0

def press_update(hwnd: int) -> bool:
    import ctypes
    from ctypes import wintypes
    result = wintypes.DWORD(0)
    ok = ctypes.windll.user32.SendMessageTimeoutW(wintypes.HWND(hwnd), TDM_CLICK_BUTTON, ID_UPDATE, 0, 2, 10000, ctypes.byref(result))
    return bool(ok)

def parse_args(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument('--from-url', required=True)
    ap.add_argument('--from-version', required=True)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--draft')
    mode.add_argument('--live', action='store_true')
    ap.add_argument('--to-version', required=True)
    ap.add_argument('--repo', default='mattkerr09/docket-site')
    return ap.parse_args(argv)

def stand_in(a, work: Path) -> tuple[ThreadingHTTPServer, Path] | None:
    print(f'==> the test build {a.to_version} and its update signature, from draft {a.draft}')
    dl = work / 'draft'
    subprocess.run(['gh', 'release', 'download', a.draft, '-R', a.repo, '-D', str(dl), *(x for n in installer_names(a.to_version) for x in ('-p', n, '-p', n + '.sig'))], check=True)
    new = select_path(dl, installer_names(a.to_version))
    sig = new.with_name(new.name + '.sig')
    if not (check(new.is_file(), f'{new.name} is on the draft') and check(sig.is_file(), f'{sig.name} is on the draft')):
        return None
    (status, cn) = signer(new)
    check(status == 'Valid' and cn == PUBLISHER_CN, f'{new.name}: {status}, signer CN {cn!r}')
    print(f'==> {HOST} on this machine only: hosts entry, a throwaway CA in the root store, local HTTPS')
    (ca, cert, key) = make_tls(work)
    print('        ' + subprocess.run(['certutil', '-addstore', '-f', 'Root', str(ca)], capture_output=True, text=True).stdout.strip().splitlines()[-1])
    with hosts_path().open('a', encoding='ascii') as f:
        f.write(f'\n127.0.0.1 {HOST}\n')
    subprocess.run(['ipconfig', '/flushdns'], capture_output=True)
    manifest = json.dumps({'version': a.to_version, 'notes': 'update-proof test build, never released', 'pub_date': utc_now(), 'platforms': {'windows-x86_64': {'signature': sig.read_text().strip(), 'url': f'https://{HOST}/updtest/{new.name}'}}}).encode()
    httpd = serve(cert, key, manifest, new)
    probe = ps(f"(Invoke-WebRequest -UseBasicParsing -Uri 'https://{HOST}/updater.json').StatusCode")
    check(probe.strip() == '200', f'Windows itself fetches https://{HOST}/updater.json from the stand-in ({probe!r})')
    return (httpd, new)

def run_proof(a, evidence: dict, cleanup: ExitStack) -> float | None:
    work = Path(tempfile.mkdtemp(prefix='update-proof-'))
    print(f'==> the published {a.from_version} installer')
    base = work / a.from_url.rsplit('/', 1)[-1]
    if a.live and urlsplit(a.from_url).hostname == HOST:
        request = urllib.request.Request(a.from_url, headers={'User-Agent': FEED_USER_AGENT})
        with urllib.request.urlopen(request, timeout=30) as response, base.open('wb') as target:
            shutil.copyfileobj(response, target)
    else:
        urllib.request.urlretrieve(a.from_url, base)
    (status, cn) = signer(base)
    check(status == 'Valid' and cn == PUBLISHER_CN, f'{base.name}: {status}, signer CN {cn!r}')
    folder = install(base)
    if not folder:
        return None
    app = folder / 'docket.exe'
    before = file_version(app)
    evidence['installed_before'] = before
    check(before == a.from_version, f'installed {app} reports {file_version(app)} (want {a.from_version})')
    if a.live:
        if any(hosts_maps(hosts_path().read_text(errors='replace'), h) for h in (HOST, LIVE_HOST)):
            check(False, 'the hosts file maps an update host; a live proof needs the real feed')
            return None
        try:
            raw = fetch_feed(LIVE_FEED_URL)
            feed = read_feed(raw, a.to_version)
        except Exception as exc:
            check(False, f'the live feed offers {a.to_version}: {exc}')
            return None
        asset = urlsplit(feed['url'])
        public_url = asset._replace(netloc=asset.netloc.rsplit('@', 1)[-1], query='', fragment='').geturl()
        evidence['feed'] = {'version': feed['version'], 'pub_date': feed['pub_date'], 'url': public_url}
        print(f"==> the live feed offers {feed['version']} ({feed['pub_date']}): {public_url}")
        check(True, f'the live feed offers {a.to_version}')
        name = asset.path.rsplit('/', 1)[-1]
        installer = work / 'live-installer.exe'
        urllib.request.urlretrieve(feed['url'], installer)
        check(name in installer_names(a.to_version), f'{name} is a published installer name for {a.to_version}')
        (status, cn) = signer(installer)
        check(status == 'Valid' and cn == PUBLISHER_CN, f'{name}: {status}, signer CN {cn!r}')
    else:
        setup = stand_in(a, work)
        if setup is None:
            return None
        (httpd, new) = setup
        cleanup.callback(httpd.shutdown)
    print(f'==> open the installed {a.from_version} and press Update')
    if not a.live:
        REQUESTS.clear()
    log = cleanup.enter_context((work / 'app-stderr.log').open('w'))
    started = time.time()
    subprocess.Popen([str(app)], cwd=str(folder), stdout=log, stderr=subprocess.STDOUT)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    (hwnd, deadline) = (0, time.time() + DIALOG_WAIT)
    while time.time() < deadline and (not hwnd):
        hwnd = find_dialog(app)
        if not hwnd:
            time.sleep(2)
    if check(bool(hwnd), f"the app opened its '{DIALOG_TITLE}' dialog ({time.time() - started:.0f}s after opening)"):
        dialog_lines = [line.strip() for line in ps(READ_DIALOG, timeout=60).splitlines()]
        evidence['dialog_lines'] = dialog_lines
        for line in dialog_lines:
            print(f'        dialog says: {line[:160]}')
        if a.live:
            dialog = ' '.join(dialog_lines)
            check(f'Check Engine {a.to_version} is available' in dialog, f'the dialog offers {a.to_version}')
            check(f'You are on {a.from_version}' in dialog, f'the dialog says you are on {a.from_version}')
        shoot('update-dialog.png')
        check(press_update(hwnd), f'Update pressed (TDM_CLICK_BUTTON, button {ID_UPDATE})')
        gone = time.time() + 15
        while time.time() < gone and find_dialog(app):
            time.sleep(1)
        check(not find_dialog(app), 'the dialog closed after the click')
    else:
        shoot('no-update-dialog.png')
        if a.live:
            return started
    clicked = time.time()
    if not a.live:
        check(any((p == '/updater.json' for (p, _, _) in REQUESTS)), 'the app fetched the manifest from the stand-in')
    print(f'==> the update installs and the app reopens as {a.to_version}')
    (deadline, version) = (time.time() + VERSION_WAIT, '')
    while time.time() < deadline:
        if app.is_file():
            version = evidence['installed_after'] = file_version(app)
        else:
            version = ''
        if version == a.to_version:
            break
        time.sleep(5)
    if not a.live:
        check(any((p.startswith('/updtest/') and code == 200 for (p, _, code) in REQUESTS)), f'the app downloaded {new.name} from the stand-in')
    check(version == a.to_version, f'the installed docket.exe now reports {version!r} (want {a.to_version})')
    check(record_install(folder, 'new'), 'the update kept one renamed uninstall entry and Start menu shortcut')
    relaunched = ''
    deadline = time.time() + RELAUNCH_WAIT
    while time.time() < deadline and (not relaunched):
        relaunched = ps(f"""Get-Process docket -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -eq '{app}' -and $_.StartTime -gt (Get-Date).AddSeconds(-{int(time.time() - clicked) + 1}) }} | ForEach-Object {{ "$($_.Id) started $($_.StartTime.ToString('HH:mm:ss'))" }}""")
        if not relaunched:
            time.sleep(3)
    evidence['relaunched'] = relaunched
    check(bool(relaunched), f"Docket was started again from {folder} after the click ({relaunched or 'none'})")
    health = None
    for _ in range(HEALTH_TRIES):
        try:
            with urllib.request.urlopen('http://127.0.0.1:8801/health', timeout=3) as r:
                health = json.loads(r.read().decode() or '{}')
                break
        except Exception:
            time.sleep(3)
    health_check = "the reopened app's engine answers /health"
    check(health is not None, health_check if a.live else f'{health_check} ({health})')
    health_version = health.get('version') if isinstance(health, dict) else None
    evidence['health_version'] = health_version
    if a.live or health_version:
        check(health_version == a.to_version, f'its engine reports version {health_version}')
    shoot('after-update.png')
    if not a.live:
        print('==> requests the stand-in served')
        for (path, ua, code) in REQUESTS:
            print(f'        {code} {path}  ({ua[:60]})')
    log.close()
    tail = (work / 'app-stderr.log').read_text(errors='replace').splitlines()
    print("==> the app's own update lines")
    for line in [ln for ln in tail if '[update]' in ln][-15:]:
        print('        ' + line)
    return started

def main() -> int:
    a = parse_args()
    FAILURES.clear()
    CHECKS.clear()
    evidence = {'mode': 'live' if a.live else 'stand-in', 'from_version': a.from_version, 'to_version': a.to_version, 'feed': None, 'installed_before': None, 'installed_after': None, 'health_version': None, 'relaunched': '', 'dialog_lines': [], 'started_utc': utc_now(), 'runner': os.environ.get('RUNNER_NAME'), 'image_os': os.environ.get('ImageOS'), 'image_version': os.environ.get('ImageVersion')}
    started = None
    try:
        with ExitStack() as cleanup:
            started = run_proof(a, evidence, cleanup)
    except (Exception, KeyboardInterrupt) as exc:
        traceback.print_exc()
        check(False, f'the update proof stopped ({type(exc).__name__}: {str(exc)[:200]})')
    finally:
        try:
            write_readback(readback(**evidence, finished_utc=utc_now(), failures=list(FAILURES)))
        except OSError as exc:
            check(False, f'readback.json could not be written ({type(exc).__name__})')
    elapsed = f' ({time.time() - started:.0f}s from opening the app)' if started is not None else ''
    print(f"\n{('UPDATE PROOF ok: every check held' if not FAILURES else 'UPDATE PROOF FAILED: ' + '; '.join(FAILURES))}{elapsed}")
    return 1 if FAILURES else 0
if __name__ == '__main__':
    sys.exit(main())
