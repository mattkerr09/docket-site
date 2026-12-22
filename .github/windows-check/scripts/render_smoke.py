from __future__ import annotations
import json
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit
SITE = 'https://docketseo.app/'
MISSING = 'https://docketseo.app/render-smoke-test-page-that-does-not-exist/'

def is_product_page(url: str, title: str) -> bool:
    page = urlsplit(url)
    return page.scheme == 'https' and page.netloc in {'docketseo.app', 'checkengineseo.com'} and any((name in title for name in ('Docket', 'Check Engine')))
UTF8_TITLE = 'Docket smoke — café, über, 日本'

class _Utf8Page(BaseHTTPRequestHandler):

    def do_GET(self):
        body = f"<!doctype html><html><head><meta charset='utf-8'><title>{UTF8_TITLE}</title></head><body><p>{UTF8_TITLE}</p></body></html>".encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

def run(helper: Path, *args: str, timeout: float=90) -> subprocess.CompletedProcess:
    return subprocess.run([str(helper), *args], capture_output=True, timeout=timeout)

def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    helper = Path(sys.argv[1]).resolve()
    if not helper.is_file():
        print(f'no helper at {helper}')
        return 2
    failures: list[str] = []
    tmp = Path(tempfile.gettempdir())
    before = set(tmp.glob('docket-render-*'))

    def check(ok: bool, what: str) -> None:
        print(('  ok    ' if ok else '  FAIL  ') + what)
        if not ok:
            failures.append(what)
    print(f'==> {helper.name}: the standard capture of {SITE}')
    p = run(helper, SITE, '--timeout', '45')
    check(p.returncode == 0, f"exits 0 (got {p.returncode}; stderr: {p.stderr.decode(errors='replace').strip()[:200]})")
    try:
        d = json.loads(p.stdout.decode('utf-8', 'replace'))
    except ValueError:
        d = {}
        check(False, 'stdout is one JSON object')
    if d:
        check(d.get('status') == 200, f"status is 200, read back from the navigation (got {d.get('status')!r})")
        check(is_product_page(str(d.get('final_url', '')), str(d.get('title', ''))), f"final_url and title identify the page it loaded (got {d.get('final_url')!r}, {d.get('title')!a})")
        check(len(d.get('html', '')) > 5000, f"html is the whole document ({len(d.get('html', ''))} chars)")
        check(int(d.get('text_length', 0)) > 500, f"text_length counts visible text ({d.get('text_length')})")
        check(int(d.get('link_count', 0)) > 10, f"link_count counts anchors ({d.get('link_count')})")
        check(isinstance(d.get('settled'), bool), 'settled is reported, as a boolean')
        for key in ('script_srcs', 'paints', 'dom_content_loaded', 'load_event', 'transfer_size'):
            check(key in d, f'carries {key!r}, which renderer.py reads')
    print('==> non-ASCII survives as UTF-8 (a page served by this script)')
    server = HTTPServer(('127.0.0.1', 0), _Utf8Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        p = run(helper, f'http://127.0.0.1:{server.server_address[1]}/', '--timeout', '30')
        try:
            title = json.loads(p.stdout.decode('utf-8')).get('title', '')
        except ValueError:
            title = None
        check(title == UTF8_TITLE, f'the title comes back exactly, em dash, accents and kanji (got {title!a})')
    finally:
        server.shutdown()
    print(f'==> the status code for a page that does not exist')
    p = run(helper, MISSING, '--timeout', '45')
    try:
        status = json.loads(p.stdout.decode('utf-8', 'replace')).get('status')
    except ValueError:
        status = None
    check(status == 404, f'status is 404, not 0 and not 200 (got {status!r}, exit {p.returncode})')
    print('==> --width reaches a real viewport')
    p = run(helper, SITE, '--width', '375', '--probe', 'window.innerWidth')
    out = p.stdout.decode().strip()
    check(p.returncode == 0 and out == '375', f'window.innerWidth is 375 (got {out!r}, exit {p.returncode})')
    probes = Path(tempfile.mkdtemp(prefix='docket-smoke-probe-'))
    print('==> --probe-file reads the expression from a file')
    (probes / 'sync.js').write_text('window.innerWidth + 1', encoding='utf-8')
    p = run(helper, SITE, '--width', '375', '--probe-file', str(probes / 'sync.js'))
    out = p.stdout.decode().strip()
    check(p.returncode == 0 and out == '376', f"the file's expression ran (got {out!r}, exit {p.returncode})")
    print('==> --await waits for a Promise')
    (probes / 'later.js').write_text('new Promise(r => setTimeout(() => r({later: document.title.length > 0}), 300))', encoding='utf-8')
    p = run(helper, SITE, '--probe-file', str(probes / 'later.js'), '--await')
    out = p.stdout.decode().strip()
    check(p.returncode == 0 and out == '{"later":true}', f'the resolved value came back (got {out!r}, exit {p.returncode})')
    print('==> axe-core runs through --probe-file --await, as the Public Site Check runs it')
    axe = Path(__file__).resolve().parents[1] / 'backend' / 'seo_engine' / 'access' / 'vendor' / 'axe-core' / 'axe.min.js'
    (probes / 'axe.js').write_text('(function(){\n' + axe.read_text(encoding='utf-8') + "\nreturn axe.run(document, {runOnly: {type: 'rule', values: ['color-contrast']}}).then(r => ({version: r.testEngine.version, checked: r.passes.length + r.violations.length + r.incomplete.length}));\n})()", encoding='utf-8')
    p = run(helper, SITE, '--probe-file', str(probes / 'axe.js'), '--await', '--timeout', '60')
    try:
        got = json.loads(p.stdout.decode('utf-8'))
    except ValueError:
        got = {}
    check(p.returncode == 0 and got.get('version') == '4.14.0' and (got.get('checked', 0) > 0), f'axe 4.14.0 ran on the page (got {got!r}, exit {p.returncode})')
    for f in probes.iterdir():
        f.unlink()
    probes.rmdir()
    print('==> a probe whose value cannot be serialised is refused, not printed as null')
    p = run(helper, SITE, '--probe', 'undefined')
    check(p.returncode == 5, f'exit 5, as the Swift helper does (got {p.returncode}, stdout {p.stdout.decode().strip()!r})')
    print('==> an unknown flag is refused rather than ignored')
    p = run(helper, SITE, '--no-such-flag', timeout=30)
    check(p.returncode == 2, f'exit 2 (got {p.returncode})')
    if sys.platform == 'win32':
        print('==> every run removed its browser profile')
        left = sorted(set(tmp.glob('docket-render-*')) - before)
        check(not left, f'no docket-render-* folder left in {tmp} ({len(left)} left: {[x.name for x in left][:5]})')
    print()
    if failures:
        print(f"{len(failures)} of the render contract's assertions failed.")
        return 1
    print('every assertion held.')
    return 0
if __name__ == '__main__':
    sys.exit(main())
