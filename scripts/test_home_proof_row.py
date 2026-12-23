#!/usr/bin/env python3
"""Check the built home proof row on both sides of the sale expiry."""
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

from articles.comparisons import AGENCY_SEO_MONTHLY, SEO_AUDIT_RANGE, _verified_note, source_link
from render import FOUNDING_ENDS_AT, N_CHECKS, OFFER, FOUNDING_NOW, FOUNDING_END_DAY_US, LATER_STR, SALE_NAME, _human_date
from test_launch_price_copy import scratch


BUILD_HOME = """
import datetime
import runpy
import sys
from unittest.mock import patch

instant = datetime.datetime.fromisoformat(sys.argv[1])

class BuildClock(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return instant.astimezone(tz) if tz else instant.astimezone().replace(tzinfo=None)

with patch("datetime.datetime", BuildClock):
    sys.path.insert(0, "scripts/articles")
    runpy.run_path("scripts/articles/home.py", run_name="__main__")
"""


def check_home(site, opened):
    html = (site / "index.html").read_text()
    recording = json.loads((site.parent / "data/hero-recording.json").read_text())
    source = f"Our screen recording, {_human_date(recording['recorded'])}"
    expected = [
        (str(recording["seconds"]), "seconds to audit this whole site", source, "#hero-recording"),
        (str(recording["pages"]), "pages read in that run", source, "#hero-recording"),
        (str(N_CHECKS), "checks in every audit", "The full list", "/checks/"),
    ]

    hero = re.search(r'<section class="hero-sec">.*?</section>', html, re.S)[0]
    price = (f"{SALE_NAME}: {FOUNDING_NOW} once through {FOUNDING_END_DAY_US}. Then {LATER_STR}."
             if opened else OFFER["variants"][0]["checkengine"])
    assert f'<strong data-checkout-price="checkengine">{price}</strong>' in hero
    assert bool(re.search(r'<p class="price-line">(?:<[^>]+>)*Black Friday sale:', html.replace(hero, "", 1))) == opened
    notes = html.split('<div class="hero-notes">', 1)[1].split('<div class="wrap-wide hero-media-wrap">', 1)[0]
    rows = re.findall(r'<div class="caps-in metrics">.*?\n</div>', notes, re.S)
    assert len(rows) == 1, rows
    actual = []
    for tile in ElementTree.fromstring(rows[0]):
        link = tile.find('p[@class="cap-src"]/a')
        actual.append((tile.findtext('div[@class="cap-n"]'), tile.findtext('p[@class="cap-l"]'),
                       link.text, link.get("href")))
    assert actual == expected, actual
    assert html.count('id="hero-recording"') == 1
    assert re.search(r'<figure class="hero-media" id="hero-recording">\s*<video\b', html)
    assert not re.search(r"Point (?:Docket|Check Engine) at any site", html)

    agency = (
        f"Agencies average {AGENCY_SEO_MONTHLY} a month for SEO "
        f'({source_link("Ahrefs", "https://ahrefs.com/blog/seo-pricing/")}) '
        f"and one audit is quoted at {SEO_AUDIT_RANGE} "
        f'({source_link("SEOProfy", "https://seoprofy.com/blog/seo-audit-pricing/")}).'
    )
    note = _verified_note("audit-agency-prices-home", closing="Prices vary with the work and the site.")
    expected_tail = '<p class="hero-note">No page meter, no credit counter, nothing to check before you run an audit.</p>'
    assert notes.split(rows[0], 1)[1].strip() == expected_tail + "\n</div>\n</div>"
    comparison = html.split("<!-- ================= COMPARISON ================= -->", 1)[1].split("</section>", 1)[0]
    assert " ".join(f'<p class="hero-note">{agency}</p> {note.strip()}'.split()) in " ".join(comparison.split())
    assert comparison.count(note.strip()) == html.count(note.strip()) == 1


def main():
    end = dt.datetime.fromisoformat(FOUNDING_ENDS_AT.replace("Z", "+00:00"))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SITE_BRAND="checkengine", TZ="UTC")
    env.pop("DOCKET_DEPLOY", None)
    env.pop("DOCKET_OFFER_NOW", None)
    with tempfile.TemporaryDirectory(prefix="test-home-proof-row-") as temporary:
        destination = Path(temporary)
        scratch(destination)
        for opened, instant in ((True, end - dt.timedelta(hours=2)), (False, end + dt.timedelta(seconds=1))):
            result = subprocess.run([sys.executable, "-c", BUILD_HOME, instant.isoformat()],
                                    cwd=destination, env=env, capture_output=True, text=True)
            assert result.returncode == 0, result.stdout + result.stderr
            check_home(destination / "site", opened)
    print("PASS home proof numbers, source links and agency note before and after the sale expiry")


if __name__ == "__main__":
    main()
