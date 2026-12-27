#!/usr/bin/env python3
"""Check answer boxes and their tracking tags in the current built site."""
from __future__ import annotations

from html import unescape
import re
import sys

from render import ANSWER_BOX_SKIP, LINK_ARMS, SITE, WINDOWS, PRICE_COMPACT, OFFER, REFUND_DAYS


SECTIONS = ("learn", "how-to", "vs", "best")
NOINDEX = re.compile(r'<meta\b[^>]*\bname="robots"[^>]*\bcontent="[^"]*\bnoindex\b', re.I)
MAIN = re.compile(r'<main\b[^>]*>(.*?)</main>', re.S)
BOX = re.compile(r'<aside class="callout compact answer-box">.*?</aside>', re.S)
LINK = re.compile(r'<a\b[^>]*\shref="/(buy|dl)/\?src=([^&"]*)[^"\s]*"[^>]*>')
TAG = re.compile(r'[a-z0-9_.-]{1,60}')
BAD_COPY = re.compile(r'%|\bsave\b|\bwas\s+\$', re.I)
STRIKE = re.compile(r'<(?:s|del)\b|line-through', re.I)


def main() -> int:
    errors = []
    longest = (0, "")
    longest_answer = (0, "")
    for section in SECTIONS:
        checked = 0
        skipped = []
        pages = sorted((SITE / section).glob("*/index.html"))
        if not pages:
            errors.append(f"/{section}/: no built pages")
        for page in pages:
            slug = page.parent.name
            route = f"/{section}/{slug}/"
            key = (section, slug)
            html = page.read_text(encoding="utf-8")
            links = list(LINK.finditer(html))
            answers = [link for link in links if link[1] == "buy" and link[2].endswith("-answer")]
            if key in ANSWER_BOX_SKIP or key in LINK_ARMS:
                skipped.append((route, "registered search test"))
                if any("-answer" in link[2] for link in links):
                    errors.append(f"{route}: found an answer tag on a search test page")
                continue
            if NOINDEX.search(html):
                skipped.append((route, "noindex"))
                continue
            main_body = MAIN.search(html)
            if not main_body:
                errors.append(f"{route}: missing main body")
                continue
            body = main_body[1].partition('<section class="faq"')[0]
            lead, heading, _ = body.partition("<h2")
            if not heading or 'class="buy-block' in lead:
                skipped.append((route, "early buy block" if heading else "no h2 in the article"))
                if answers:
                    errors.append(f"{route}: found an answer link on a skipped page")
                continue

            checked += 1
            for link in links:
                tag = link[2]
                longest = max(longest, (len(tag), tag))
                if not TAG.fullmatch(tag):
                    errors.append(f"{route}: invalid /{link[1]}/ tag {tag!r} ({len(tag)} characters)")

            box = BOX.search(lead)
            if len(answers) != 1 or box is None or lead[box.end():].strip():
                errors.append(f"{route}: expected one Buy answer box immediately before the first h2")
                continue
            box_start = main_body.start(1) + box.start()
            box_end = main_body.start(1) + box.end()
            answer = answers[0]
            if not box_start <= answer.start() < box_end:
                errors.append(f"{route}: Buy answer link is outside the box")
            if not any(link[1] == "buy" and box_end <= link.start() < main_body.end(1) and link != answer
                       for link in links):
                errors.append(f"{route}: missing the existing Buy link after the box")

            box_links = list(LINK.finditer(box[0]))
            download_tags = [link[2] for link in box_links if link[1] == "dl"]
            expected_downloads = [answer[2] + "-try-free"]
            if WINDOWS:
                expected_downloads.append(answer[2] + "-try-free-win")
            if download_tags != expected_downloads:
                errors.append(f"{route}: wrong answer box download tags {download_tags}")
            for link in box_links:
                longest_answer = max(longest_answer, (len(link[2]), link[2]))
                if f'data-ev-button="{link[2]}"' not in link[0]:
                    errors.append(f"{route}: answer box event button does not match {link[2]!r}")

            copy = unescape(re.sub(r'<[^>]+>', ' ', box[0]))
            label = body[answer.end() - main_body.start(1):].partition("</a>")[0]
            offer = PRICE_COMPACT + "." + (" " + OFFER["then"] if OFFER["then"] else "")
            line = re.sub(r"<[^>]*>", "", box[0].partition("</div>")[2]).strip()
            if label != "Buy Check Engine" or copy.count(PRICE_COMPACT) != 1 or line != f"{offer} {REFUND_DAYS}-day refund.":
                errors.append(f"{route}: expected one current offer and refund below Buy Check Engine")
            if BAD_COPY.search(copy.replace(PRICE_COMPACT, "")) or STRIKE.search(box[0]):
                errors.append(f"{route}: price comparison in the answer box")
            if len(copy.split()) >= 30:
                errors.append(f"{route}: answer box must be under 30 words")

        print(f"{section}: {checked} checked, {len(skipped)} skipped")
        for route, reason in skipped:
            print(f"  {route} {reason}")
    for section, slug in sorted(ANSWER_BOX_SKIP):
        if not (SITE / section / slug / "index.html").is_file():
            errors.append(f"/{section}/{slug}/: missing built search test page")
    print(f"Longest page tag: {longest[0]} characters, {longest[1]}")
    print(f"Longest answer box tag: {longest_answer[0]} characters, {longest_answer[1]}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
