"""Assign kept crawler pages to guides and render their October counts."""
from __future__ import annotations

import argparse
import json
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import facts as F
from articles.ai_crawler_pages import _n, _p, _role

OUTPUT = F.ROOT / "data" / "guide-crawler-links-2026-12.json"
MAX_ROWS = 32

# In tie-breaking order. Each metric is a heading, its group and its row field.
NAMED_BLOCKED = ("Name it and block every path", "overall", "named_blocked")
RESPECT = ("Follows robots.txt, per the list", None, "respect")
GUIDES = {
    "/how-to/fix-ai-crawler-access/": (["search", "assistant", "user"], NAMED_BLOCKED),
    "/learn/ai-search-visibility/": (["search", "assistant", "user"], NAMED_BLOCKED),
    "/how-to/see-ai-assistant-traffic-in-analytics/": (
        ["assistant", "user"], ("Named in the top 1,000", "top", "named")),
    "/learn/does-noindex-stop-ai-crawlers/": (["training", "ignores", "other"], RESPECT),
    "/learn/crawler-directives/": (["training", "ignores", "other"], RESPECT),
    "/learn/what-is-robots-txt/": (["training", "ignores", "other"], RESPECT),
    "/how-to/fix-ai-crawlers-blocked-by-your-cdn/": (
        ["ignores", "other"], ("Share with a whole-site block", "overall", "blocked_pct")),
}
ROLE_LABELS = {
    "search": "Search",
    "assistant": "Assistant",
    "user": "User",
    "training": "Training",
    "ignores": "Listed as not following robots.txt",
    "other": "Other",
}


def _path(row: dict) -> str:
    return f'/ai-crawlers/{row["slug"]}/'


def _kept_rows() -> list[dict]:
    # Replay the original December guide selection only when deriving tables.
    # Search visibility is independent of which examples the guides feature.
    excluded = set(json.loads((F.ROOT / "data/noindex-2026-12.json").read_text())["paths"])
    return [row for row in F.ai_crawler_pages()["rows"]
            if row["publish"] and _path(row) not in excluded]


def derive() -> dict:
    guides = {path: {"roles": roles, "tokens": []} for path, (roles, _) in GUIDES.items()}
    for row in sorted(_kept_rows(), key=lambda row: row["token"].casefold()):
        role = _role(row)
        eligible = [guide for guide in guides.values() if role in guide["roles"]]
        if len(eligible) < 2:
            raise ValueError(f'Fewer than two eligible guides for {row["token"]}')
        for guide in sorted(eligible, key=lambda guide: len(guide["tokens"]))[:2]:
            guide["tokens"].append(row["token"])
    counts = {path: len(guide["tokens"]) for path, guide in guides.items()}
    if max(counts.values()) > MAX_ROWS:
        raise ValueError(f"Guide row limit of {MAX_ROWS} exceeded: {counts}")
    return guides


def _cell(row: dict, group: str | None, field: str) -> str:
    if group is None:
        return f'“{escape(row[field])}”'
    value = row[group][field]
    return _p(value) if field == "blocked_pct" else _n(value)


def render_section(path: str, question: str) -> str:
    guide = F.guide_crawler_links()[path]
    heading, group, field = GUIDES[path][1]
    by_token = {row["token"]: row for row in F.ai_crawler_pages()["rows"] if row["publish"]}
    by_role = {role: [] for role in guide["roles"]}
    for token in guide["tokens"]:
        row = by_token[token]
        cells = (f'<a href="{escape(_path(row))}">{escape(token)}</a>',
                 f'“{escape(row["function"])}”', _n(row["overall"]["named"]), _cell(row, group, field))
        by_role[_role(row)].append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")

    headers = ("Name", "Purpose, per the list", "Files naming it", heading)
    head = "".join(f'<th scope="col">{escape(label)}</th>' for label in headers)
    groups = "\n".join(
        f'<tbody><tr><th scope="rowgroup" colspan="4">{ROLE_LABELS[role]}</th></tr>\n'
        + "\n".join(rows) + "\n</tbody>"
        for role, rows in by_role.items() if rows
    )
    method = F.ai_crawler_pages()["method"]
    return f'''
<section id="related-crawler-names">
<h2>{escape(question)}</h2>
<p>These {_n(len(guide["tokens"]))} names come from the community ai.robots.txt list.
The counts come from {_n(method["readable"])} readable robots.txt files read in {escape(method["month"])}.</p>
<div class="wrap-tbl"><table class="cmp">
<thead><tr>{head}</tr></thead>
{groups}
</table></div>
</section>
'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", required=True)
    parser.parse_args()
    OUTPUT.write_text(json.dumps(derive(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(F.ROOT)}")


if __name__ == "__main__":
    main()
