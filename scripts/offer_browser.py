"""Loopback browser tests, with local route fulfilment for sandboxes that deny bind."""
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
from urllib.parse import urlsplit

import sealed
from offer_clock import snapshot
from verify_offer_matches_clock import SITE, problems

ROUTES = ("/", "/pricing/", "/download/", "/vs/screaming-frog-alternative/",
          "/tools/robots-txt-tester/", "/best/screaming-frog-alternatives/", "/thank-you/")
WIDTHS = ((375, 667), (1280, 800))
BUY = 'main a[href^="/buy/?src="]:visible'
OWN = '[data-checkout-price="checkengine"], [data-offer-copy]'


def instant(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc)


def playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        other = shutil.which("python3.11")
        if other and not os.path.samefile(other, sys.executable):
            os.execv(other, [other, "-B", *sys.argv])
        raise
    return sync_playwright()


def build(root, ms):
    from test_thank_you_review_ask import scratch_copy, environment
    scratch_copy(root)
    env = dict(environment(root), DOCKET_OFFER_NOW=instant(ms).isoformat())
    for script in ("build.py", "verify_offer_matches_clock.py"):
        result = subprocess.run([sys.executable, "-B", "scripts/" + script], cwd=root,
                                env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        assert result.returncode == 0, (ms, script, result.stdout[-1200:])
    return root / "site"


class Local(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def launch_sealed(pw, local=(), *, persistent_scrollbars=False):
    """A browser with no route to the internet, proved before it is handed over. `local` names the test's own server."""
    cache = Path.home() / "Library/Caches/ms-playwright"
    args = ["--mute-audio", "--disable-background-networking"]
    options = {}
    if persistent_scrollbars:
        options["ignore_default_args"] = ["--hide-scrollbars"]
        args.append("--disable-features=OverlayScrollbar")
    shell = next(cache.glob("chromium_headless_shell-*/**/chrome-headless-shell"), None)
    # Never add --single-process: it crashes the headless shell on macOS, one crash box each time.
    return sealed.launch_sealed(pw.chromium, local=local, args=args, executable_path=shell, **options)


@contextmanager
def pages(pw, site, size, ms, mode="normal", start=launch_sealed):
    browser = server = None
    try:
        try:
            server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Local, directory=str(site)))
        except PermissionError:
            print("Loopback bind denied, using local HTTP route fulfilment")
        if server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
        place = f"127.0.0.1:{server.server_port if server else 8080}"
        origin = "http://" + place
        browser = start(pw, [place])
        ctx = browser.new_context(viewport=dict(zip(("width", "height"), size)),
                                  java_script_enabled=mode != "off", reduced_motion="reduce",
                                  is_mobile=size[0] == 375, has_touch=True, service_workers="block")
        ctx.set_default_timeout(8000)
        ctx.add_init_script(f"Date.now = () => {ms}")
        held, navs, errors = [], [], []

        def serve(route):
            url = urlsplit(route.request.url)
            if not route.request.url.startswith(origin + "/"):
                return route.abort()
            if url.path == "/buy/":
                navs.append(route.request.url)
                return route.fulfill(status=204, body="")
            if url.path == "/checkout-offers.js":
                if mode == "blocked":
                    return route.abort()
                if mode in ("delay", "cached"):
                    held.append(route)
                    return
            if server:
                return route.continue_()
            path = (site / url.path.lstrip("/")).resolve()
            if path.is_dir():
                path /= "index.html"
            if site in path.parents and path.is_file():
                return route.fulfill(path=path)
            route.abort()

        ctx.route("**/*", serve)
        opened = []
        for path in ROUTES:
            page = ctx.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(origin + path, wait_until="commit")
            page.wait_for_function("document.readyState !== 'loading'")
            page.evaluate("document.fonts.ready")
            opened.append(page)
        yield opened, held, navs, server
        assert not errors, errors
    finally:
        if browser:
            browser.close()
        if server:
            server.shutdown()
            server.server_close()


def check(page, expected):
    visible = page.locator(OWN).evaluate_all("""els => els.filter(el => el.getClientRects().length &&
        getComputedStyle(el).visibility !== 'hidden').map(el => el.textContent.replace(/\\.$/, ''))""")
    assert {text.casefold() for text in visible} == {expected["text"].rstrip(".").casefold()}, (page.url, visible)
    errors = problems(page.content(), expected)
    assert not errors, (page.url, errors)
    assert page.locator(BUY).count() > 0, page.url
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url
