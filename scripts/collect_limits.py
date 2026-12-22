#!/usr/bin/env python3
"""What actually bounds a crawl, read from the shipped code.

limits.json used to be typed by hand with a note saying where the numbers came
from. That note was accurate and the numbers still went stale the moment the
page cap became unlimited, which is the whole argument for this file: a figure
only a person can reproduce will drift, and this one is printed on /download/.

Every value here is read out of the source rather than restated. The UI clamp
comes from ui/src/app.js because that is the number a desktop user can actually
type, and it is a different thing from the engine default.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
import app_path  # noqa: E402

import json
import re
import sys
from pathlib import Path

APP = app_path.find()
sys.path.insert(0, str(APP / "backend"))
OUT = Path(__file__).resolve().parent.parent / "data" / "limits.json"


def _ui_clamp() -> tuple[int, int]:
    src = (APP / "ui" / "src" / "app.js").read_text()
    m = re.search(r"max_pages:\s*clampInt\([^,]+,\s*(\d+),\s*(\d+),", src)
    if not m:
        raise SystemExit("could not read the UI page clamp from app.js")
    return int(m.group(1)), int(m.group(2))


def _whole_site() -> tuple[int, int, int]:
    """What the app sends for "The whole site", its default (1.3.175): pages, depth, and the clock in seconds."""
    src = (APP / "ui" / "src" / "app.js").read_text()
    scope = re.search(r"\bnormal:\s*\{ pages: (\d+),\s*depth: (\d+) \}", src)
    clock = re.search(r"const WHOLE_SITE_SECONDS = (\d+);", src)
    if not (scope and clock):
        raise SystemExit("could not read the whole-site audit's limits from app.js")
    if scope.groups() != ("0", "0"):
        raise SystemExit("the app's whole-site audit has a page or depth limit again: rewrite facts.crawl_stops first")
    return int(scope.group(1)), int(scope.group(2)), int(clock.group(1))


def main() -> None:
    from seo_engine.crawler import CrawlConfig, Crawler
    from seo_engine.fetcher import DOCKET_TOKEN, USER_AGENT

    cfg = CrawlConfig(start_url="https://example.com")
    ui_lo, ui_hi = _ui_clamp()
    whole_pages, whole_depth, whole_seconds = _whole_site()

    # 0 is the sentinel for "this dimension does not stop the crawl". It is
    # only meaningful alongside what DOES stop it, so both travel together.
    data = {
        "page_cap_removed": ui_lo == 0,
        "ui_default_pages": whole_pages,
        "ui_default_depth": whole_depth,
        "ui_whole_site_days": round(whole_seconds / 86400),
        "cli_default_pages": cfg.max_pages,
        "ui_min_pages": ui_lo,
        "ui_max_pages": ui_hi,
        "max_depth_default": cfg.max_depth,
        "wall_clock_seconds": int(cfg.max_seconds),
        "wall_clock_minutes": round(cfg.max_seconds / 60),
        "delay_seconds": cfg.delay,
        "concurrency": cfg.concurrency,
        # For /bot/: the name a robots.txt group can address, the full string
        # every request carries, and the longest Crawl-delay honoured.
        "user_agent_token": DOCKET_TOKEN,
        "user_agent": USER_AGENT,
        "robots_delay_cap_seconds": int(Crawler.MAX_ROBOTS_DELAY),
        "note": (
            "Read from seo_engine.crawler.CrawlConfig and the clamp in "
            "ui/src/app.js by scripts/collect_limits.py, so the published "
            "figures cannot drift from the shipped ones. There is no page "
            "ceiling: 0 means the page count does not stop the crawl. It is "
            "still bounded — by the wall clock, by the frontier running dry, "
            "and in practice by memory, because every page is held in a list. "
            "Publishing 'unlimited' without those three would be a promise the "
            "program cannot keep."),
    }
    OUT.write_text(json.dumps(data, indent=2) + "\n")
    print(f"page cap removed: {data['page_cap_removed']} | default "
          f"{data['cli_default_pages']} | wall clock "
          f"{data['wall_clock_minutes']}m | depth {data['max_depth_default']}")


if __name__ == "__main__":
    main()
