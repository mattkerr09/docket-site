#!/usr/bin/env python3
"""Check the HTML and crawler copy without executing page JavaScript."""
import argparse
from datetime import datetime
from html import unescape
import json
from pathlib import Path
import re

from offer_clock import dated_prices, snapshot

SITE = Path(__file__).resolve().parents[1] / "site"
SCHEMA = re.compile(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.I | re.S)
NODE = re.compile(r'<(span|strong)\b[^>]*data-checkout-price=["\'](\w+)["\'][^>]*>(.*?)</\1>', re.S)
PROMO = re.compile(r'(?:\d+% off, (?:only )?|[Oo]nly )\$[\d.]+ until \w+ \d+')
#: The next price, after the offer line of a price box. Only this element may name an amount that is not today's.
THEN = re.compile(r'<(span|strong)\b([^>]*\bdata-sale-then\b[^>]*)>(.*?)</\1>', re.S)
#: The home page's sale bar, written by its own script: the sale line and the next price in one span, word for word.
BAR = re.compile(r'(<div\b[^>]*\bid="year-sale"[^>]*>(?:(?!</div>).)*?<span>)(.*?)(</span>)', re.S)
#: Pages a buyer decides on. Each must say the next price while a sale runs.
PRICE_BOXES = ("index.html", "pricing/index.html", "download/index.html")
# Competitor plans are recurring or explicitly named rows, never our one-time offer.
PLAN = re.compile(r'\$\d+, \$\d+ and \$\d+ a month|SEOptimer Pro\s*\$\d+(?=\s*10 crawls)|\$\d+(?:\.\d\d)? a month\b')


def plain(raw):
    raw = re.sub(r'<!--.*?-->|<(script|style)\b[^>]*>.*?</\1>', ' ', raw, flags=re.S | re.I)
    return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', raw)).split())


def objects(value):
    if isinstance(value, dict):
        yield value
        value = list(value.values())
    if isinstance(value, list):
        for item in value:
            yield from objects(item)


def problems(raw, expected):
    errors = set()
    label = expected["text"].rstrip(".")
    # The same words inside a sentence: "Check Engine is only $19.99 until January 31."
    inside = re.sub(r"^Only ", "only ", label)
    for _, attrs, text in THEN.findall(raw):
        if plain(text) != expected["then"] or bool(re.search(r"\bhidden\b", attrs)) == bool(expected["then"]):
            errors.add(f"wrong next price {plain(text)!r}")
    # Data for search engines names today's price only. The next one is for a reader, on the page.
    if any("data-sale-then" in source or expected["then"] and expected["then"] in plain(source)
           for source in SCHEMA.findall(raw)):
        errors.add("the next price is in structured data")
    raw = THEN.sub("", raw)
    for _, text, _ in BAR.findall(raw):
        if not expected["sale"] or plain(text) != f'{label}. {expected["then"]}':
            errors.add(f"wrong sale bar {plain(text)!r}")
    if expected["then"]:
        raw = BAR.sub(lambda m: m[1] + m[2].replace(expected["then"], "", 1) + m[3], raw)
    for _, key, text in NODE.findall(raw):
        target = expected["labels"].get(key)
        if target is None or plain(text) != (target.rstrip(".") if key in ("crisp", "outlier") else target):
            errors.add(f"wrong {key} checkout text {plain(text)!r}")
    for kind, copy in re.findall(r'<span data-offer-copy="(\w+)">(.*?)</span>', raw, re.S):
        if plain(copy).rstrip(".") not in (label, inside) or plain(copy).endswith(".") != (kind == "sentence" or label.endswith(".")):
            errors.add("wrong offer in prose")
    # Exclude only the separately verified labels, even after a browser
    # serializes boolean attributes as empty strings.
    own = NODE.sub(lambda m: m[0] if m[2] == "checkengine" else "", raw)
    body = plain(re.sub(r'<head\b.*?</head>', '', own, flags=re.S | re.I))
    surfaces = [body, *re.findall(r'<title>(.*?)</title>', own, re.I | re.S)]
    surfaces.extend(value for _, value in re.findall(r"""<meta\b[^>]*\bcontent=(["'])(.*?)\1""", own, re.I))
    for amount in re.findall(r'<a\b[^>]*\bdata-ev-price="([^"]*)"', own):
        if not re.fullmatch(r'\d+(?:\.\d{1,2})?', amount) or round(float(amount) * 100) != expected["cents"]:
            errors.add("wrong Buy event price")
    for source in SCHEMA.findall(own):
        try:
            data = json.loads(source)
        except ValueError:
            errors.add("invalid JSON-LD")
            continue
        for obj in objects(data):
            surfaces.extend(value for value in obj.values() if isinstance(value, str))
            if obj.get("@type") != "Offer" or obj.get("name") == "Free" and str(obj.get("price")) == "0":
                continue
            if (str(obj.get("price")) != f'{expected["cents"] / 100:.2f}'
                    or obj.get("priceValidUntil") != expected["valid"] or label not in body):
                errors.add("JSON-LD price or validity differs from visible offer")
    if re.search(r'<a\b[^>]*href="/buy/\?src=', raw) and label not in body:
        errors.add("missing visible offer")
    amounts = {re.search(r'\$[\d]+(?:\.\d+)?', row["checkengine"])[0] for row in expected["variants"]}
    for text in surfaces:
        text = ' '.join(unescape(text).split())
        for price in PROMO.findall(text):
            if price not in (label, inside):
                errors.add(f"unexpected offer {price!r}")
        rest = text.replace(label, '').replace(inside, '')
        if re.search(r'(?:Check Engine(?: SEO)?|Docket) (?:is|costs) \$\d+|^\$\d+(?:\.\d+)? once\b', rest):
            errors.add("unexpected one-time price")
        rest = PLAN.sub('', rest)
        for amount in amounts:
            if re.search(re.escape(amount) + r'(?:\.00)?(?!\d|\.\d)', rest):
                errors.add(f"unexpected amount {amount}")
    return sorted(errors)


def without_dated_line(raw, expected):
    """llms.txt has one line with today's price and the next one, both dated. Only that exact line may name the next price."""
    line = f"Price: {dated_prices(expected)}\n"
    if not expected["sale"]:
        return raw, True
    return raw.replace(line, "", 1), raw.count(line) == 1


def self_test(expected):
    for clock, words in (("2026-12-23T22:00:00", "Then $39."), ("2026-12-25T04:59:58", "Then $39."),
                         ("2026-12-25T05:00:00", "Then $39."), ("2027-02-01T04:59:59.999", "Then $39."),
                         ("2027-02-01T05:00:00", "")):
        assert snapshot(datetime.fromisoformat(clock + "+00:00"))["then"] == words, clock
    right = expected["text"]
    stale = next(row["checkengine"] for row in expected["variants"] if row["checkengine"] != right)
    for name, values, fail in (("right", [right], False), ("stale", [stale], True),
                               ("two prices", [right, stale], True)):
        page = ''.join(f'<p>{text}</p>' for text in values)
        assert bool(problems(page, expected)) == fail, name
    paid = {"@type": "Offer", "price": f'{expected["cents"] / 100:.2f}', "priceValidUntil": expected["valid"]}
    def schema(**changes):
        return f'<script type="application/ld+json">{json.dumps(dict(paid, **changes))}</script>'
    assert not problems(right + schema(), expected)
    assert problems(right + schema(price="0.01"), expected)
    assert problems(right + schema(priceValidUntil="2000-01-01"), expected)
    assert problems(f'<head><title>{right}</title></head>' + schema(), expected)
    assert problems(f'<meta name="description" content="{stale}">{right}', expected)
    hidden = "" if expected["then"] else " hidden"
    assert not problems(right + f'<span data-sale-then{hidden}>{expected["then"]}</span>', expected)
    assert problems(right + '<span data-sale-then>Then $1.</span>', expected)
    assert problems(right + '<span data-sale-then hidden>Then $1.</span>', expected)
    if expected["then"]:
        assert problems(f'{right} {expected["then"]}', expected), "the next price outside its own element"
        for ahead in (f'{right} {expected["then"]}', f'{right}<span data-sale-then> {expected["then"]}</span>'):
            answer = {"@type": "Answer", "text": ahead}
            block = f'<script type="application/ld+json">{json.dumps(answer)}</script>'
            assert "the next price is in structured data" in problems(right + block, expected), ahead
    def bar(words):
        return f'{right}<div class="year-sale" id="year-sale"><a href="/pricing/"><b>New Year sale:</b> <span>{words}</span></a></div>'
    assert bool(problems(bar(f'{right.rstrip(".")}. {expected["then"]}'), expected)) == (not expected["sale"]), "sale bar"
    for words in (stale, f'{right.rstrip(".")}. Then $1.', f'{right.rstrip(".")}. {expected["then"]} {expected["then"] or stale}'):
        assert problems(bar(words), expected), words
    assert not problems(right + '<div id="year-sale" hidden></div><p><span>Other words</span></p>', expected), "empty bar"
    sister = expected["labels"]["crisp"].rstrip(".")
    cross_sell = f'<li data-sister-offer=""><span data-checkout-price="crisp">{sister}</span>.</li>'
    assert not problems(right + cross_sell, expected)
    assert problems(right + cross_sell.replace(sister, stale), expected)
    if expected["sale"]:
        line = f"Price: {dated_prices(expected)}\n"
        assert not problems(without_dated_line(right + "\n" + line, expected)[0], expected)
        assert problems(without_dated_line(line + stale, expected)[0], expected)
        assert not without_dated_line(right, expected)[1]
    print("Offer fixtures passed (right, stale, two prices)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    expected = snapshot()
    if args.self_test:
        self_test(expected)
        return 0
    pages = sorted(SITE.rglob("*.html"))
    bad = 0
    for page in pages + [SITE / "llms.txt"]:
        raw = page.read_text(encoding="utf-8")
        if page.suffix == ".txt":
            raw = re.sub(r"(?m)^> ?", "", raw)
            raw, dated = without_dated_line(raw, expected)
            if not dated:
                bad += 1
                print("llms.txt: the price line does not give the sale prices with their dates")
        errors = problems(raw, expected)
        if str(page.relative_to(SITE)) in PRICE_BOXES and not THEN.search(raw):
            errors.append("the price box does not name the next price")
        if errors:
            bad += 1
            print(f"{page.relative_to(SITE)}: {', '.join(errors)}")
    print(f"{len(pages)} pages and llms.txt checked, {bad} failing")
    return int(bool(bad) or not pages)


if __name__ == "__main__":
    raise SystemExit(main())
