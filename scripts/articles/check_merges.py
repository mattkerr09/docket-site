"""Read the December moves and share sourced check copy with the fix guides."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from html import escape
from pathlib import Path

import facts as F

PATH = Path(__file__).resolve().parents[2] / "data/check-merges-2026-12.json"


def load() -> list[dict]:
    return json.loads(PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _data() -> dict:
    return F.check_pages()


def check_row(check_id: str) -> dict:
    return next(row for row in _data()["rows"] if row["id"] == check_id)


def sentences(row: dict, field: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", row[field]["text"])


def finding_wording(row: dict, check_id: str, pattern: str) -> str:
    """Select the literal part of a saved finding title, without its count."""
    for finding in row["evidence"]["findings"]:
        if finding["check_id"] == repr(check_id) and (match := re.search(pattern, finding["title"])):
            return match[0]
    raise ValueError(f"Missing report wording in {check_id}: {pattern}")


def check_reference(check_id: str) -> str:
    """Retain the old card's catalogue label, source and area denominator."""
    row = check_row(check_id)
    audits = row["field_audits"]
    return (
        f'<p><strong>{escape(row["title"])}</strong> '
        f'(<code>{escape(row["source"]["function"])}</code>, revision '
        f'<code>{_data()["source_revision"][:8]}</code>). '
        f'Our <a href="/learn/audit-tool-accuracy/">field audits</a> found issues '
        f'across the {escape(row["lane_label"])} area on '
        f'{audits["found"]} of the {audits["sites"]} sites. '
        'That figure cannot tell you how often this particular check came up.</p>'
    )


def check_section(row: dict, heading: str, *paragraphs: str, related: bool = False) -> str:
    copy = "".join(f"<p>{escape(paragraph)}</p>\n" for paragraph in paragraphs)
    audits = row["field_audits"]
    source = row["source"]
    more = (f'<p><a href="{escape(row["guide"])}">{escape(row["guide_title"])}</a></p>\n'
            if related else "")
    return (
        f'<section id="check">\n<h2>{escape(heading)}</h2>\n{copy}{more}'
        f'<p>In our <a href="/learn/audit-tool-accuracy/">field audits</a>, '
        f'{audits["found"]} of {audits["sites"]} sites had findings in {escape(row["lane_label"])}. '
        'Those totals cover the whole area.</p>\n'
        f'<p>Engine source for this check is <code>{escape(source["function"])}</code> in '
        f'<code>{escape(source["file"])}</code>, at revision '
        f'<code>{_data()["source_revision"][:8]}</code>.</p>\n'
        '</section>\n'
    )
