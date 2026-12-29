#!/usr/bin/env python3
"""Masked shared share for the AI crawler pages.

A page's sentences are taken from its main content with layout, promo blocks and any block that sits on more than
30% of all pages removed. Every block-level element counts on its own: a heading, a list item and a table cell are
each at least one sentence. Each sentence is masked (the crawler's names become SUBJECT, numbers become NUMBER).
The share is the part of a page's sentences whose masked form is also on another crawler page. Read on
2 December 2026 the median was 0.936 over the 168 crawler pages.

usage: crawler_masked_share.py SITE_DIR [--max-median 0.50] slug [slug ...]
Prints one line per slug and the median; exits 1 when the median is not under --max-median.
Needs Beautiful Soup and lxml.
"""
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString
from bs4.element import Comment, Tag

WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
NUMBER = re.compile(r"\d+(?:[.,:/-]\d+)*")
SENTENCE = re.compile(r"(?<=[.!?])(?:[”’\"])?\s+(?=[A-Z0-9“\"‘])")
BLOCK = set(("address article aside blockquote dd details div dl dt fieldset "
             "figcaption figure form h1 h2 h3 h4 h5 h6 li main ol p pre "
             "section summary table tbody td th thead tr ul").split())
LAYOUT = "header, nav, footer, .crumb, .byline, .skip-link, [role=navigation]"
PROMO = (".buy-block, .buy-strip, #try, .phone-download, .hero-cta, "
         ".home-sale-slot, .cta-band, .tool-step-up, .free-audit-path, "
         ".sale-bar, .sale-banner, .download-block, .top-buy")


def norm(s):
    return " ".join(s.split())


def words(s):
    return WORD.findall(s.lower().replace("’", "'"))


def phrase(s):
    return norm(s).casefold()


def blocks(root):
    out, chunk = [], []

    def flush():
        block = norm("".join(chunk))
        if words(block):
            out.append(block)
        chunk.clear()

    def walk(node):
        if isinstance(node, Comment):
            return
        if isinstance(node, NavigableString):
            chunk.append(str(node))
        elif isinstance(node, Tag):
            if node.name in BLOCK:
                flush()
            if node.name == "br":
                chunk.append(" ")
            for child in node.children:
                walk(child)
            if node.name in BLOCK:
                flush()

    walk(root)
    flush()
    return out


def page_blocks(file):
    h = BeautifulSoup(file.read_text(encoding="utf-8"), "lxml")
    for tag in h.select("script, style, template, noscript, svg, [hidden]"):
        if tag.parent:
            tag.decompose()
    root = h.find("main") or h.find("article") or h.body or h
    for tag in root.select(LAYOUT):
        if tag.parent:
            tag.decompose()
    for tag in root.select(PROMO):
        if tag.parent:
            tag.decompose()
    return blocks(root)


def mask(s, subjects):
    for subject in sorted(set(subjects), key=lambda x: (-len(x), x)):
        if subject:
            s = re.sub(r"(?<![\w])" + re.escape(subject) + r"(?![\w])", " SUBJECT ", s, flags=re.I)
    return phrase(NUMBER.sub(" NUMBER ", s))


def measure(site):
    registry = json.loads((site.parent / "data" / "ai-crawler-pages-2026-10.json").read_text(encoding="utf-8"))
    names = {r["slug"]: [r["token"], r["slug"], *r["spellings"]] for r in registry["rows"]}
    pages, block_df = {}, Counter()
    for file in sorted(site.rglob("*.html")):
        b = page_blocks(file)
        pages[file] = b
        block_df.update({phrase(x) for x in b})
    boiler = {b for b, n in block_df.items() if n > .30 * len(pages)}
    masked, freq = {}, Counter()
    for slug, subjects in names.items():
        file = site / "ai-crawlers" / slug / "index.html"
        if file not in pages:
            continue
        kept = [b for b in pages[file] if phrase(b) not in boiler]
        sentences = [x for b in kept for x in SENTENCE.split(b) if words(x)]
        masked[slug] = [mask(x, subjects) for x in sentences]
        freq.update(set(masked[slug]))
    return {slug: (sum(freq[x] > 1 for x in m) / max(1, len(m)), len(m),
                   sum(len(words(x)) for x in m)) for slug, m in masked.items()}


def main(argv):
    limit = 0.50
    if "--max-median" in argv:
        i = argv.index("--max-median")
        limit = float(argv[i + 1])
        del argv[i:i + 2]
    site, slugs = Path(argv[0]).resolve(), argv[1:]
    shares = measure(site)
    missing = [s for s in slugs if s not in shares]
    if missing:
        print("no built crawler page for:", ", ".join(missing))
        return 1
    chosen = slugs or sorted(shares)
    for slug in chosen:
        share, n, w = shares[slug]
        print(f"{share:.3f}  {n:>3} sentences  {w:>4} words  {slug}")
    median = statistics.median(shares[s][0] for s in chosen)
    print(f"median {median:.3f} over {len(chosen)} pages (all {len(shares)} crawler pages: "
          f"{statistics.median(v[0] for v in shares.values()):.3f}); limit under {limit:.2f}")
    return 0 if median < limit else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
