"""Check the slim sale strip on guide and inner pages. Run after scripts/build.py."""
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
from unittest.mock import patch

import render
from offer_clock import CHECKOUT, snapshot

SITE = Path(__file__).resolve().parent.parent / "site"
STRIP = re.compile(r'<aside class="sale-strip"[^>]*>.*?</aside>', re.S)
EXCLUDED = ["", "pricing", "download", "buy", "dl", "thank-you", "legal/terms", "legal/privacy",
            "legal/refunds", "legal/chrome-extension",
            "checks/security-https", "ai-crawlers/gptbot"]  # the Buy button after their answer has the sale line
INCLUDED = ["learn/seo-audit", "learn/what-is-a-url", "learn/what-is-a-404-error", "tools/website-checker", "index/ai-directives"]

# Four clock times: the holiday sale, the first second of the next one, its last day, and after it.
TIMES = [("2026-12-22T12:00:00+00:00", "50% off, only $19.50 until December 24"),
         ("2026-12-25T05:00:00+00:00", "27% off, only $28.47 until January 31"),
         ("2027-01-31T12:00:00+00:00", "27% off, only $28.47 until January 31"),
         ("2027-02-01T05:00:00+00:00", None)]


def pages():
    for page in sorted(SITE.rglob("*.html")):
        raw = page.read_text(encoding="utf-8")
        if '<main id="main">' in raw:
            yield page.relative_to(SITE), raw


def test_which_pages_have_the_strip():
    seen = guides = 0
    for path, raw in pages():
        found = STRIP.findall(raw)
        main = raw.partition('<main id="main">')[2].partition("</main>")[0]
        name = "" if str(path) == "index.html" else str(path).removesuffix("/index.html")
        left_out = (name in render.SALE_STRIP_SKIP or name.startswith("legal") or name == "404.html"
                    or (name not in render.SALE_STRIP_KEEP and render.sale_line_is_near_the_top(main)))
        assert len(found) == (0 if left_out else 1), (path, len(found))
        seen += len(found)
        guides += not found and 'class="top-buy"' in main  # their Buy button after the answer says it instead
    for name in EXCLUDED:
        assert not STRIP.search((SITE / name / "index.html").read_text()), name
    assert not STRIP.search((SITE / "404.html").read_text())
    for name in INCLUDED:
        assert STRIP.search((SITE / name / "index.html").read_text()), name
    assert seen > 50 and seen + guides > 300, (seen, guides)


def test_the_line_is_printed_once_between_header_and_content():
    for path, raw in pages():
        for strip in STRIP.findall(raw):
            assert strip.count("data-checkout-price=") == 1, path
            assert strip.count("data-sale-then") == 1, path
            assert len(re.findall(r"\$\d", strip)) == 1 + bool(render.OFFER["then"]), path
            assert '<a href="/pricing/">' in strip and "data-offer-once" in strip, path
            assert "data-offer-copy" not in strip and "offer-slot" not in strip, path
            # After the header, and before the script that writes it ahead of the first paint.
            at = raw.index(strip)
            assert raw.index("</header>") < at < raw.index("mountCheckoutOffers(window") < raw.index('<main id="main">'), path


def test_words_built_at_four_times():
    for moment, words in TIMES:
        offer = snapshot(datetime.fromisoformat(moment))
        with patch.object(render, "OFFER", offer):
            strip = STRIP.search(render.sale_strip())[0]
        opening = strip.partition(">")[0]
        assert opening.endswith(" hidden") == (words is None), (moment, opening)
        if words:
            assert f'<span data-checkout-price="checkengine">{words}</span>' in strip, (moment, strip)
            assert re.sub("<[^>]*>", "", strip.partition("<a ")[0]) == words + ". " + offer["then"]


def test_the_page_script_rewrites_and_hides_it():
    rows = json.dumps(snapshot()["rows"])
    times = json.dumps([int(datetime.fromisoformat(t).timestamp() * 1000) for t, _ in TIMES])
    answer = json.dumps({"@type": "Answer", "text": render.faq_answer(render.price_sentence())})
    harness = CHECKOUT.read_text() + """
const out = [];
const price = {textContent: "", dataset: {}, getAttribute: () => "checkengine", closest: () => null};
const strip = {}, later = {}, sister = {dataset: {sisterThen: "crisp"}};
const faq = {textContent: JSON.stringify(ANSWER)};
const document = {readyState: "complete", addEventListener() {}, querySelector: () => null,
  querySelectorAll: s => ({
    "[data-checkout-price], [data-offer-copy]": [price], "[data-offer-once]": [strip],
    "[data-sale-then]": [later], "[data-sister-then]": [sister], 'script[type="application/ld+json"]': [faq]
  }[s] || [])};
const win = {document, addEventListener() {}, setTimeout() {}, clearTimeout() {}};
for (const now of TIMES) {
  Date.now = () => now;
  if (win.checkoutClock) win.checkoutClock();
  else mountCheckoutOffers(win, ROWS.map(formatOffer));
  out.push([price.textContent, strip.hidden, later.textContent, later.hidden, sister.textContent, sister.hidden,
            JSON.parse(faq.textContent).text]);
}
console.log(JSON.stringify(out));
""".replace("TIMES", times).replace("ROWS", rows).replace("ANSWER", answer)
    got = json.loads(subprocess.check_output(["node", "-e", harness], text=True))
    for (moment, words), (text, hidden, later, gone, sister, sister_gone, faq) in zip(TIMES, got):
        offer = snapshot(datetime.fromisoformat(moment))
        assert hidden == (words is None), (moment, hidden)
        assert text == (words or "$39 once."), (moment, text)
        assert (later.strip(), gone) == (offer["then"], not words), moment
        assert (sister.strip(), sister_gone) == (offer["sisterThen"]["crisp"], not words), moment
        with patch.object(render, "OFFER", offer):
            assert faq == text.rstrip(".") + "." + render._then(), (moment, faq)


def test_fixed_height_and_tap_size():
    style = (SITE / "css/check-engine-inner.css").read_text()
    assert '<div class="sale-slot"><aside class="sale-strip"' in render.sale_strip()
    assert ".sale-slot { min-height:46px }" in style
    assert ".sale-strip[hidden] { display:none }" in style
    link = re.search(r"\.sale-strip a \{([^}]+)\}", style)[1]
    assert "min-height:44px" in link and "white-space:nowrap" in link


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("Sale strip check passed")
