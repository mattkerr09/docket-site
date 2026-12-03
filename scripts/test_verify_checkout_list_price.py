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
    def test_the_list_price_passes(self):
        code, text = run_gate(str(render.PRICE * 100))
        self.assertEqual(code, 0, text)
        self.assertIn("CHECKOUT ok", text)

    def test_the_sale_price_fails_even_if_the_sale_is_open(self):
        code, text = run_gate("1999", open_=True)
        self.assertEqual(code, 1, text)
        self.assertIn("CHECKOUT FAIL", text)

    def test_a_recorded_lower_price_passes_with_a_transition_note(self):
        previous = render.PRICE - 1
        code, text = run_gate(str(previous * 100), previous=previous)
        self.assertEqual(code, 0, text)
        self.assertIn(f"TRANSITION: the checkout still charges ${previous}", text)

    def test_a_dearer_price_fails(self):
        code, text = run_gate(str((render.PRICE + 1) * 100))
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
