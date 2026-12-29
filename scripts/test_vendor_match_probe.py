#!/usr/bin/env python3
"""The vendor-match gate must still know which vendor a build asks, now that the
customer-facing refusal names none (2026-11-20), and must never pass on nothing.

Each case builds a stand-in sidecar in a temporary dist/ and asks the gate what
it sees. The sidecar records its HTTP request without opening a socket.
"""
from __future__ import annotations

import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import verify_vendor_match as gate

PLAIN_REFUSAL = "that licence key was not recognised. copy the whole key again from your receipt email"


def sidecar(directory: pathlib.Path, body: str) -> None:
    path = directory / "docket"
    path.write_text(f"#!{sys.executable}\n{body}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


class VendorProbe(unittest.TestCase):
    SOURCE = 'BASE = _server("MADE_UP_ADDRESS", "https://live.dodopayments.com")\n'

    def ask(self, body: str, source: str = SOURCE) -> tuple:
        with tempfile.TemporaryDirectory(prefix="vendor-probe-dist.") as tmp:
            app = pathlib.Path(tmp)
            dist = app / "dist"
            dist.mkdir()
            (app / "backend/seo_engine").mkdir(parents=True)
            (app / "backend/seo_engine/licence.py").write_text(source, encoding="utf-8")
            sidecar(dist, body)
            request_log = dist / 'request.log'
            shim = dist / 'sitecustomize.py'
            shim.write_text(
                "import os, pathlib, urllib.error, urllib.request\n"
                "def request(req, timeout):\n"
                "    pathlib.Path(os.environ['REQUEST_LOG']).write_text(req.full_url)\n"
                "    raise urllib.error.HTTPError(req.full_url, 404, 'fixture refusal', {}, None)\n"
                "urllib.request.urlopen = request\n"
            )
            listener = Mock(server_address=('127.0.0.1', 9123))
            real_run = subprocess.run

            def run(*args, env, **kwargs):
                self.assertNotEqual(env['HOME'], os.environ.get('HOME'))
                child_env = dict(env, PYTHONPATH=str(dist), REQUEST_LOG=str(request_log))
                result = real_run(*args, env=child_env, **kwargs)
                self.assertEqual(result.returncode, 0, result.stderr)
                if request_log.exists():
                    request = request_log.read_text()
                    self.assertTrue(request.startswith('http://127.0.0.1:9123/'), request)
                    listener.seen.append(request.removeprefix('http://127.0.0.1:9123'))
                    request_log.unlink()
                return result

            with patch.object(gate, 'DIST', dist), \
                    patch.object(gate, '_Listener', return_value=listener), \
                    patch.object(gate.subprocess, 'run', side_effect=run):
                return gate.app_vendor()

    def test_a_refusal_that_names_dodo_still_counts(self):
        vendor, _ = self.ask('print("That licence key was not accepted by Dodo.")')
        self.assertEqual(vendor, "dodo")

    def test_a_vendor_free_refusal_is_read_from_where_the_request_goes(self):
        vendor, why = self.ask(
            "import os, urllib.request, urllib.error\n"
            "if 'MADE_UP_ADDRESS' not in os.environ:\n"
            f"    print({PLAIN_REFUSAL!r})\n    raise SystemExit(0)\n"
            "req = urllib.request.Request(os.environ['MADE_UP_ADDRESS'] + '/licenses/activate',"
            " data=b'{}', method='POST')\n"
            "try:\n    urllib.request.urlopen(req, timeout=10)\nexcept urllib.error.URLError:\n    pass\n"
            f"print({PLAIN_REFUSAL!r})"
        )
        self.assertEqual(vendor, "dodo", why)

    def test_a_vendor_free_refusal_that_asks_nobody_is_not_a_pass(self):
        vendor, why = self.ask(f"print({PLAIN_REFUSAL!r})")
        self.assertEqual(vendor, "", "nothing was compared, so it must not name a vendor")
        self.assertIn("sent no request", why)

    def test_a_source_that_names_no_address_or_two_is_not_a_pass(self):
        for source in ("", self.SOURCE + self.SOURCE.replace("MADE_UP", "SECOND")):
            vendor, why = self.ask(f"print({PLAIN_REFUSAL!r})", source)
            self.assertEqual(vendor, "", source)
            self.assertIn("nothing could be asked", why)

    def test_the_probe_never_touches_the_real_home(self):
        with tempfile.TemporaryDirectory(prefix='vendor-probe-caller.') as home, patch.dict(os.environ, {'HOME': home}):
            marker = pathlib.Path(home) / '.vendor-match-probe-marker'
            self.ask("import pathlib\n(pathlib.Path.home() / '.vendor-match-probe-marker').write_text('x')\n"
                     f"print({PLAIN_REFUSAL!r})")
            self.assertFalse(marker.exists(), 'the probe wrote into the caller HOME')


if __name__ == "__main__":
    unittest.main()
