#!/usr/bin/env python3
"""Check that the deploy gates reject the closed sale. Run after building."""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import render
import verify_checkout
import verify_founding_offer
from test_verify_checkout_list_price import _Page


ROOT = Path(__file__).resolve().parent.parent


class ClosedSaleGates(unittest.TestCase):
    def assert_offer_gate(self, expected):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = verify_founding_offer.main()
        self.assertEqual(code, expected, out.getvalue())

    def assert_offer_rejected(self, path, changed):
        original = path.read_bytes()
        path.write_text(changed, encoding="utf-8")
        try:
            self.assert_offer_gate(1)
        finally:
            path.write_bytes(original)

    def test_built_offer(self):
        with tempfile.TemporaryDirectory(prefix="closed-sale-") as temporary:
            site = Path(temporary)
            home = site / "index.html"
            pricing = site / "pricing" / "index.html"
            offer = site / "offer.json"
            pricing.parent.mkdir()
            for path in (home, pricing, offer):
                shutil.copyfile(ROOT / "site" / path.relative_to(site), path)

            with mock.patch.object(verify_founding_offer, "SITE", site):
                self.assert_offer_gate(0)
                pricing_html = pricing.read_text(encoding="utf-8")
                self.assertIn("</body>", pricing_html)
                for copy in (
                    "Black Friday sale: <strong>$19.99 once</strong> through December 2. Then $39.",
                    "Founding price",
                    "FOUNDINGDOCKET",
                ):
                    with self.subTest(copy=copy):
                        self.assert_offer_rejected(pricing, pricing_html.replace("</body>", f"<p>{copy}</p></body>", 1))

                with self.subTest(case="sale bar mount"):
                    home_html = home.read_text(encoding="utf-8")
                    self.assertIn("</body>", home_html)
                    self.assert_offer_rejected(
                        home, home_html.replace("</body>", '<div data-founding hidden></div></body>', 1))

                with self.subTest(case="offer.json founding block"):
                    data = json.loads(offer.read_text(encoding="utf-8"))
                    data["founding"] = {"code": "FOUNDINGDOCKET"}
                    self.assert_offer_rejected(offer, json.dumps(data))

    def test_checkout(self):
        url = "https://checkout.dodopayments.com/buy/pdt_test"
        for moment, due in (("2027-02-01T04:59:59.999+00:00", 1999), ("2027-02-01T05:00:00+00:00", 3900)):
            offer = render.snapshot(datetime.fromisoformat(moment))
            for opened in (True, False):
                for cents in (1999, 2847, 3900):
                    with self.subTest(moment=moment, opened=opened, cents=cents):
                        out = io.StringIO()
                        with mock.patch("urllib.request.urlopen", return_value=_Page(str(cents))), \
                                mock.patch.object(render, "FOUNDING_OPEN", opened), \
                                mock.patch.object(render, "OFFER", offer), contextlib.redirect_stdout(out):
                            code = verify_checkout._dodo(url)
                        self.assertEqual(code, int(cents != due), out.getvalue())

    def test_deploy_runs_the_gates_before_publish(self):
        lines = (ROOT / "scripts" / "deploy.sh").read_text(encoding="utf-8").splitlines()
        lines = [line.strip() for line in lines]
        publish = 'echo "==> publish site/ to gh-pages"'
        self.assertEqual(lines.count(publish), 1)
        for script in (
            "verify_checkout.py",
            "test_verify_checkout_list_price.py",
            "verify_founding_offer.py --self-test",
            "verify_founding_offer.py",
            "test_closed_sale_gates_1203.py",
        ):
            with self.subTest(script=script):
                line = f'"$PY" scripts/{script} || exit 1'
                self.assertEqual(lines.count(line), 1)
                self.assertLess(lines.index(line), lines.index(publish))


if __name__ == "__main__":
    out = io.StringIO()
    runner = unittest.TextTestRunner(stream=out)
    result = runner.run(unittest.defaultTestLoader.loadTestsFromTestCase(ClosedSaleGates))
    if not result.wasSuccessful():
        sys.stderr.write(out.getvalue())
        raise SystemExit(1)
    print("CLOSED SALE GATES ok")
