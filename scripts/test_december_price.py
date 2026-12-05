#!/usr/bin/env python3
"""Offline November gate for the announced December price. Builds stay in scratch."""
from __future__ import annotations

import datetime
import json
from pathlib import Path
import runpy
import tempfile
from unittest.mock import patch

import render

ROOT = Path(__file__).resolve().parent.parent


def check_constants():
    assert render.LATER_PRICE == render.PRICE
    assert render.LATER_STR == render._usd(render.PRICE)
    assert render.FOUNDING_NOW == f"${(render.PRICE * 100 - render.FOUNDING_OFF_CENTS) / 100:.2f}"
    bundle = render._bundle()
    assert bundle['list_prices']['Docket SEO'] == render.PRICE
    assert set(bundle['list_prices']) == set(bundle['sale_prices']) == set(bundle['apps'])
    assert bundle['separate_total'] == sum(bundle['list_prices'].values())
    assert bundle['founding_price'] < bundle['standard_price']
    changed = dict(bundle, list_prices={name: amount + 2 for name, amount in bundle['list_prices'].items()})
    with patch.object(render, '_bundle', return_value=changed), patch.object(render, 'founding_open', return_value=True):
        for app in ('Crisp', 'Outlier'):
            assert render.app_price(app) == (f"{render._usd(bundle['sale_prices'][app])} through "
                                             f"{render.FOUNDING_END_DAY_US}, then {render._usd(changed['list_prices'][app])}")
    note = (ROOT / "docs/DECEMBER_PRICE_FLIP.md").read_text()
    for name in ("PRICE", "LATER_PRICE", "LATER_STR", "FOUNDING_NOW", "FOUNDING_OPEN",
                 "FOUNDING_CODE", "FOUNDING_OFF_CENTS", "FOUNDING_ENDS_AT", "APP_LIST_PRICE_CENTS",
                 "BNPL_MIN_CENTS", "BNPL_NOTE", "PAY4"):
        assert name in note, name
    # Changing only the future constant must reach the helper and the data FAQ.
    from articles import help_pages
    with patch.object(render, "LATER_STR", "$41"), patch.object(render, "FOUNDING_OPEN", True):
        assert render.founding_price_sentence() == (f"{render.SALE_NAME}: {render.FOUNDING_NOW} once through "
                                                   f"{render.FOUNDING_END_DAY_US}. Then $41.")
        assert "Then $41." in render.founding_price_sentence()
        assert "Then $41." in help_pages.answer_values()["PRICE_WORDS"]


def check_expiry():
    expiry = datetime.datetime.fromisoformat(render.FOUNDING_ENDS_AT.replace("Z", "+00:00"))

    class DecemberClock(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return expiry.astimezone(tz)

    with patch("datetime.datetime", DecemberClock):
        closed = runpy.run_path(str(ROOT / "scripts/render.py"))
    assert not closed["FOUNDING_OPEN"]
    assert closed["PRICE_TODAY"] == render.PRICE
    assert closed["founding_price_sentence"]() == ""
    assert closed["price_sentence"]() == f"{render.PRICE_STR} once."
    for name in ("CHECKOUT_HELP", "FOUNDING_LINE", "FOUNDING_MOUNT", "PAY4", "PAY4_BUY",
                 "PAY4_FOUNDING", "BNPL_NOTE", "BNPL_NOTE_HTML"):
        assert closed[name] == "", name
    with patch("datetime.datetime", DecemberClock):
        for app in ("Crisp", "Outlier"):
            assert closed["app_price"](app) == f"{render._usd(render._bundle()['list_prices'][app])} once"
        link = closed["bundle_link"]("test", "test")
        assert f"{render._usd(render._bundle()['standard_price'])} once" in link and "$59" not in link
        assert "bought apart" not in link and "$107" not in link
    paid = [offer for offer in closed["_price_offers"](False) if offer["price"] != "0"]
    assert len(paid) == 1, paid
    assert paid[0]["price"] == f"{render.PRICE:.2f}", paid
    assert "priceValidUntil" not in paid[0], paid

    import build
    with tempfile.TemporaryDirectory(prefix="test-december-offer-") as temporary:
        destination = Path(temporary)
        with patch.object(build, "SITE", destination), patch.object(render, "FOUNDING_OPEN", False):
            build.write_offer()
        offer = json.loads((destination / "offer.json").read_text())
    assert offer["price_cents"] == build.APP_LIST_PRICE_CENTS == 5900
    assert offer["checkout_price_cents"] == render.PRICE * 100
    assert offer["founding"] is None
    assert offer["after_launch"] is None
    assert offer["instalments"] is None
    print("PASS December clock removes sale copy and Offer; offer.json founding=null and instalments=null")


def main():
    check_constants()
    check_expiry()
    # The November launch-copy gate now owns the scratch build and dated Offers.
    from test_launch_price_copy import main as launch_main
    launch_main()


if __name__ == "__main__":
    main()
