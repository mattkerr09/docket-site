#!/usr/bin/env python3
"""Check the list price and price transition with a stand-in checkout page."""
from __future__ import annotations

import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import render
import verify_checkout


class _Page:
    def __init__(self, cents: str):
        self.body = f"<html>Docket SEO Lifetime Licence License Key {cents} USD</html>".encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return self.body


def run_gate(cents: str, *, open_: bool = False, previous: int | None = None) -> tuple[int, str]:
    out = io.StringIO()
    with mock.patch("urllib.request.urlopen", lambda *a, **k: _Page(cents)), \
            mock.patch.object(render, "FOUNDING_OPEN", open_), \
            mock.patch.object(render, "PRICE_PREVIOUS", previous), contextlib.redirect_stdout(out):
        code = verify_checkout._dodo("https://checkout.dodopayments.com/buy/pdt_test")
    return code, out.getvalue()


class ListPrice(unittest.TestCase):
    def test_the_price_on_the_pages_passes(self):
        code, text = run_gate(str(render.OFFER["cents"]))
        self.assertEqual(code, 0, text)
        self.assertIn("CHECKOUT ok", text)

    def test_the_list_price_fails_during_the_sale_and_passes_after_it(self):
        for cents, price, want in ((1999, "$19.99", 1), (3900, "$39", 0)):
            with mock.patch.dict(render.OFFER, {"cents": cents, "price": price}):
                self.assertEqual(run_gate("3900")[0], want)

    def test_a_recorded_lower_price_passes_with_a_transition_note(self):
        previous = render.OFFER["cents"] // 100 - 1
        code, text = run_gate(str(previous * 100), previous=previous)
        self.assertEqual(code, 0, text)
        self.assertIn(f"TRANSITION: the checkout still charges ${previous}", text)

    def test_a_dearer_price_fails(self):
        code, text = run_gate(str(render.OFFER["cents"] + 100))
        self.assertEqual(code, 1, text)
        self.assertIn("CHECKOUT FAIL", text)


if __name__ == "__main__":
    out = io.StringIO()
    runner = unittest.TextTestRunner(stream=out)
    result = runner.run(unittest.defaultTestLoader.loadTestsFromTestCase(ListPrice))
    if not result.wasSuccessful():
        sys.stderr.write(out.getvalue())
        raise SystemExit(1)
    print("CHECKOUT LIST PRICE ok")
