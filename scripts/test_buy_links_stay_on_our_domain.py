#!/usr/bin/env python3
"""Check built Check Engine Buy links and run their forwarding script in Node."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest
from urllib.parse import parse_qsl, urlencode, urlsplit
from xml.etree import ElementTree

from lint import is_redirect_stub
from test_sale_bar_tag import TAG as SALE_BAR_TAG

SITE = Path(__file__).resolve().parent.parent / "site"
HUB_BUY = "https://kerr-affiliate-hub.kerrco.workers.dev/buy/"
BUY_ENDPOINT = HUB_BUY + "docket"
BUY_HREF = re.compile(r"/buy/\?src=([a-z0-9_.-]{1,60})")
FORWARDER = SITE / "buy/index.html"
NODE = shutil.which("node")

# The nav event opens the product page. The other links buy different products.
OTHER_BUYS = {
    ("/download/#buy", "nav"),
    (HUB_BUY + "bundle?src=docket-download-bundle", "download-bundle"),
    (HUB_BUY + "bundle?src=docket-pricing", "pricing-bundle"),
    (HUB_BUY + "crisp?src=ty-docket-xsell", "ty-docket-xsell-crisp"),
    (HUB_BUY + "outlier?src=ty-docket-xsell", "ty-docket-xsell-outlier"),
}

# Source tags from the original checkout anchors and the four home next steps.
# Keep historical tags in the forwarding tests so old links still work.
BEFORE_TAGS = set("""
about-page ai-assistants ai-crawlers-addsearchbot ai-crawlers-agentdatabot ai-crawlers-ai2bot
ai-crawlers-ai2bot-deepresearcheval ai-crawlers-ai2bot-dolma ai-crawlers-aihitbot ai-crawlers-aiwebindex
ai-crawlers-amazon-kendra ai-crawlers-amazon-qbusiness ai-crawlers-amazonbot ai-crawlers-amazonbuyforme
ai-crawlers-amzn-searchbot ai-crawlers-amzn-user ai-crawlers-andibot ai-crawlers-anomura
ai-crawlers-anthropic-ai ai-crawlers-apifybot ai-crawlers-apifywebsitecontentcrawler ai-crawlers-applebot
ai-crawlers-applebot-extended ai-crawlers-aranet-searchbot ai-crawlers-atlassian-bot ai-crawlers-awario
ai-crawlers-azureai-searchbot ai-crawlers-bedrockbot ai-crawlers-bigsur-ai ai-crawlers-bixelbot
ai-crawlers-bravebot ai-crawlers-brightbot ai-crawlers-buddybot ai-crawlers-bytespider ai-crawlers-ccbot
ai-crawlers-channel3bot ai-crawlers-chatglm-spider ai-crawlers-chatgpt-agent ai-crawlers-chatgpt-user
ai-crawlers-claude-code ai-crawlers-claude-web ai-crawlers-cloudflare-autorag
ai-crawlers-cloudflarebrowserrenderingcrawler ai-crawlers-cloudvertexbot ai-crawlers-code
ai-crawlers-cohere-ai ai-crawlers-cohere-training-data-crawler ai-crawlers-cotoyogi ai-crawlers-cragcrawler
ai-crawlers-crawl4ai ai-crawlers-crawlspace ai-crawlers-cursor ai-crawlers-datenbank-crawler
ai-crawlers-deepseekbot ai-crawlers-devin ai-crawlers-diffbot ai-crawlers-diffbot-user ai-crawlers-doubaobot
ai-crawlers-duckassistbot ai-crawlers-echobot-bot ai-crawlers-echoboxbot ai-crawlers-erniebot
ai-crawlers-exabot ai-crawlers-exasearchbot ai-crawlers-facebookbot ai-crawlers-facebookexternalhit
ai-crawlers-factset-spyderbot ai-crawlers-firecrawlagent ai-crawlers-friendlycrawler
ai-crawlers-geisthaus-pagefetcher ai-crawlers-gemini-deep-research ai-crawlers-google-agent
ai-crawlers-google-cloudvertexbot ai-crawlers-google-extended ai-crawlers-google-firebase
ai-crawlers-google-notebooklm ai-crawlers-googleagent-mariner ai-crawlers-googleother
ai-crawlers-googleother-image ai-crawlers-googleother-video ai-crawlers-gptbot ai-crawlers-grokbot
ai-crawlers-henkbot ai-crawlers-hunyuan ai-crawlers-iaskbot ai-crawlers-iaskspider ai-crawlers-icc-crawler
ai-crawlers-imagesiftbot ai-crawlers-imagespider ai-crawlers-img2dataset ai-crawlers-index
ai-crawlers-isscyberriskcrawler ai-crawlers-kagi-fetcher ai-crawlers-kangaroo-bot ai-crawlers-keenablebot
ai-crawlers-kimi-agent ai-crawlers-kimi-searchbot ai-crawlers-kimi-user ai-crawlers-kimibot
ai-crawlers-klaviyoaibot ai-crawlers-kunatocrawler ai-crawlers-laion-huggingface-processor
ai-crawlers-laiondownloader ai-crawlers-lcc ai-crawlers-linerbot ai-crawlers-linguee-bot ai-crawlers-linkupbot
ai-crawlers-manus-user ai-crawlers-meta-externalagent ai-crawlers-meta-externalfetcher
ai-crawlers-meta-webindexer ai-crawlers-mistralai-index ai-crawlers-mistralai-training
ai-crawlers-mistralai-user ai-crawlers-moonshotbot ai-crawlers-mozilla-tabstack
ai-crawlers-mycentralaiscraperbot ai-crawlers-netestate-imprint-crawler ai-crawlers-notebooklm
ai-crawlers-novaact ai-crawlers-oai-adsbot ai-crawlers-oai-searchbot ai-crawlers-omgili ai-crawlers-omgilibot
ai-crawlers-openai ai-crawlers-opencode ai-crawlers-operator ai-crawlers-pangubot ai-crawlers-panscient
ai-crawlers-perplexity-user ai-crawlers-perplexitybot ai-crawlers-petalbot ai-crawlers-phindbot
ai-crawlers-poggio-citations ai-crawlers-poseidon-research-crawler ai-crawlers-qodercli
ai-crawlers-qualifiedbot ai-crawlers-querit-searchbot ai-crawlers-queritbot ai-crawlers-quillbot
ai-crawlers-qwenbot ai-crawlers-reflectionbot ai-crawlers-sbintuitionsbot ai-crawlers-scrapy
ai-crawlers-semrushbot-ocob ai-crawlers-semrushbot-swa ai-crawlers-shap-user ai-crawlers-shapbot
ai-crawlers-sidetrade-indexer-bot ai-crawlers-spider ai-crawlers-tavilybot ai-crawlers-terracotta
ai-crawlers-thinkbot ai-crawlers-tiktokspider ai-crawlers-timpibot ai-crawlers-tongyibot ai-crawlers-trae
ai-crawlers-twinagent ai-crawlers-useai ai-crawlers-velenpublicwebcrawler ai-crawlers-wardbot
ai-crawlers-webzio-extended ai-crawlers-wpbot ai-crawlers-wrtnbot ai-crawlers-xai-grok ai-crawlers-yak
ai-crawlers-yandexadditional ai-crawlers-yandexadditionalbot ai-crawlers-yibot ai-crawlers-yiyanbot
ai-crawlers-youbot ai-crawlers-zanistabot best-free-compared best-no-subscription best-windows-crawlers
check-ai-citable-facts check-ai-crawler-access check-ai-dead-crawler-directive check-ai-edge-access
check-ai-entity check-ai-extractability check-ai-freshness-signal check-ai-llms-txt check-ai-rendering
check-ai-unmeasurable-optout check-brand-logo check-brand-name-consistency check-brand-positioning
check-brand-social-consistency check-brand-visual-consistency check-brand-voice-consistency
check-content-ai-slop check-content-competing-pages check-content-dates check-content-eeat
check-content-js-rendering check-content-lang-mismatch check-content-language-scope check-content-placeholder
check-content-readability check-content-topic-gaps check-cvr-dead-contact
check-cvr-form-friction check-cvr-funnel check-cvr-message-match check-cvr-no-cta check-cvr-pricing
check-cvr-social-proof check-cvr-unusable-phone check-cvr-value-prop check-index-broken check-index-byte-cap
check-index-canonical check-index-depth check-index-duplicate-content
check-index-meta-refresh check-index-redirects check-index-robots-blocks-all
check-index-sitemap check-index-soft-404 check-index-soft-404-pages check-index-url-hygiene check-index-www
check-intl-hreflang-self
check-links-http-on-https check-links-internal-volume
check-links-money-page-weak-inlinks check-links-nav-not-in-html check-links-outbound-quality
check-links-pagination check-local-applicable check-local-contact-signals check-local-geo-targeting
check-local-nap check-local-reviews check-local-schema check-mar-ad-pixels check-mar-analytics
check-mar-consent check-mar-email-capture check-mar-stack check-mar-utm-hygiene check-onpage-anchors
check-onpage-description check-onpage-headings check-onpage-images check-onpage-lang check-onpage-title
check-perf-cls-risk check-perf-compression check-perf-modern-images check-perf-page-weight
check-perf-redirect-cost check-perf-render-blocking check-perf-ttfb check-schema-incomplete
check-schema-missing check-schema-opportunity check-schema-price
check-security-headers check-security-https check-security-mixed-content check-social-favicon
check-social-open-graph check-social-twitter checks-index corrections-page download-steps for-agencies
for-developers for-ecommerce for-local-business for-saas
home-after-compare home-after-faq home-after-recording home-after-robots home-closer home-hero
how-to-analytics-findings-name-the-tag how-to-audit-your-site-from-an-ai-assistant how-to-backlink-audit
how-to-check-a-page-for-noindex how-to-check-mobile-seo-from-a-crawl how-to-content-audit
how-to-cta-findings-that-miss-the-form how-to-find-broken-links-and-seo-problems
how-to-findings-that-flag-correct-pages how-to-fix-a-site-that-says-something-different-every-page
how-to-fix-a-site-that-sounds-like-several-companies how-to-fix-ai-crawler-access
how-to-fix-ai-crawlers-blocked-by-your-cdn how-to-fix-broken-outbound-links how-to-fix-compression-and-caching
how-to-fix-conflicting-canonicals how-to-fix-duplicate-title-tags how-to-fix-heading-structure
how-to-fix-hreflang-return-tags how-to-fix-image-seo-problems how-to-fix-invalid-hreflang-codes
how-to-fix-lang-attribute-mismatch how-to-fix-layout-shift how-to-fix-meta-refresh-redirects
how-to-fix-missing-open-graph-tags how-to-fix-missing-security-headers
how-to-fix-navigation-that-needs-javascript how-to-fix-pages-competing-for-one-search
how-to-fix-paginated-pages-that-canonicalise-to-page-1 how-to-fix-phone-links-that-will-not-dial
how-to-fix-redirect-problems how-to-fix-sameas-that-claims-the-wrong-accounts how-to-fix-soft-404s
how-to-fix-structured-data-errors how-to-fix-structured-data-that-does-not-match-the-page
how-to-fix-your-money-pages-first how-to-gate-a-deploy-on-seo-regressions
how-to-hreflang-targets-that-look-dead how-to-identical-content-three-causes how-to-javascript-seo-audit
how-to-json-ld-parser-errors how-to-outrank-a-bigger-competitor how-to-pages-an-audit-could-not-reach
how-to-placeholder-text-findings how-to-redirect-http-to-https how-to-schema-type-is-a-claim
how-to-see-ai-assistant-traffic-in-analytics how-to-sitemap-urls-that-are-not-stale
how-to-stop-indexing-site-search-and-cart-pages how-to-tell-a-rate-limit-from-a-block
how-to-test-a-page-as-googlebot how-to-traffic-drop-after-november-2026-core-update
how-to-what-your-site-says-you-are-called how-to-when-a-check-cannot-see-your-markup
how-to-when-a-field-is-there-and-still-missing how-to-where-an-audit-looks-for-your-address
how-to-write-title-tags-that-fit howto-favicon howto-image-formats howto-link-text howto-meta-descriptions
howto-nap howto-render-blocking howto-thin-content howto-ttfb hub-best hub-for hub-how-to hub-learn hub-vs
index-ai-crawler-blocking-2026-10 index-ai-directives index-llms-txt-adoption-2026-10
learn-ada-title-ii-website-dates learn-ai-crawler-directives learn-ai-crawlers-and-sitemaps
learn-ai-search-visibility learn-ai-sounding-copy learn-ai-substitution learn-answer-extractability
learn-audit-tool-accuracy learn-brand-consistency learn-canonical-tags learn-claude-search-crawlers
learn-click-depth-and-orphan-pages learn-conversion-audit learn-crawler-directives learn-dead-contact-address
learn-does-cloudflare-block-gptbot learn-does-noindex-stop-ai-crawlers
learn-domain-authority-without-a-subscription learn-email-capture-audit learn-free-seo-audit-api
learn-google-ai-answer-clicks
learn-googlebot-2mb-limit learn-index-coverage learn-internal-link-equity learn-internal-utm-links
learn-javascript-rendering learn-log-file-analysis learn-marketing-tag-audit learn-page-weight
learn-priority-model learn-sameas-entity-signals learn-seo-audit learn-seo-audit-report learn-site-monitoring
learn-trust-and-authorship-signals learn-url-structure learn-what-docket-checks learn-what-is-a-404-error
learn-what-is-a-favicon learn-what-is-a-sitemap learn-what-is-a-subdomain learn-what-is-a-url
learn-what-is-alt-text learn-what-is-claudebot learn-what-is-https learn-what-is-llms-txt
learn-what-is-robots-txt learn-what-is-structured-data learn-who-blocks-googlebot learn-www-vs-non-www
mac-options-page page-faq page-help page-score-card page-support pricing-page sf-alternatives-page
tools-ai-crawler-checker tools-checker-result tools-http-header-checker tools-hub tools-jsonld-checker
tools-llms-txt-generator tools-meta-checker tools-redirect-checker tools-robots-tester tools-seo-checker
tools-serp-preview tools-title-ii-date tools-website-checker vs-ahrefs vs-contentking-seranking vs-page
vs-screamingfrog-semrush vs-seomator vs-seoptimer-top vs-sitebulb-jetoctopus vs-sr-sf best-white-label
wordpress-compared
""".split())

MOVED_BUY_TAGS = {
    "ai-crawlers/ai2bot-deepresearcheval/index.html": "ai-crawlers-ai2bot-deepresearcheval",
    "ai-crawlers/ai2bot-dolma/index.html": "ai-crawlers-ai2bot-dolma",
    "ai-crawlers/notebooklm/index.html": "ai-crawlers-notebooklm",
    "ai-crawlers/yandexadditional/index.html": "ai-crawlers-yandexadditional",
    "checks/ai-dead-crawler-directive/index.html": "check-ai-dead-crawler-directive",
    "checks/ai-unmeasurable-optout/index.html": "check-ai-unmeasurable-optout",
    "checks/intl-hreflang-self/index.html": "check-intl-hreflang-self",
    "checks/local-applicable/index.html": "check-local-applicable",
    "checks/schema-opportunity/index.html": "check-schema-opportunity",
    "support/index.html": "page-support",
}


class Anchors(HTMLParser):
    def __init__(self, raw):
        super().__init__()
        self.anchors = []
        self.noscript = False
        self.feed(raw)

    def handle_starttag(self, tag, attrs):
        if tag == "noscript":
            self.noscript = True
        if tag == "a":
            self.anchors.append((dict(attrs), self.noscript))

    def handle_endtag(self, tag):
        if tag == "noscript":
            self.noscript = False


class BuyLinks(unittest.TestCase):
    def test_built_buy_links(self):
        tags = set()
        redirected_tags = set()
        count = 0
        fallbacks = []
        for page in sorted(SITE.rglob("*.html")):
            raw = page.read_text(encoding="utf-8")
            relative = page.relative_to(SITE)
            moved_tag = MOVED_BUY_TAGS.get(relative.as_posix())
            if moved_tag and "<main" not in raw and is_redirect_stub(raw):
                redirected_tags.add(moved_tag)
            for attrs, noscript in Anchors(raw).anchors:
                href = attrs.get("href", "")
                event = attrs.get("data-ev")
                button = attrs.get("data-ev-button")
                if href.startswith(BUY_ENDPOINT):
                    # The two required /buy/ fallback anchors are the only exceptions.
                    self.assertEqual(page, FORWARDER, (page, href))
                    self.assertEqual(href, BUY_ENDPOINT + "?src=site-buy")
                    self.assertIsNone(event)
                    self.assertIn("nofollow", attrs.get("rel", "").split())
                    fallbacks.append((attrs.get("id"), noscript))
                    continue
                if (href, button) in OTHER_BUYS or (event != "Buy" and not href.startswith("/buy/")):
                    continue
                with self.subTest(page=relative, href=href):
                    match = BUY_HREF.fullmatch(href)
                    self.assertIsNotNone(match)
                    self.assertEqual(event, "Buy")
                    self.assertIn("nofollow", attrs.get("rel", "").split())
                    self.assertTrue(attrs.get("data-ev-price"))
                    src = match[1]
                    self.assertEqual(button, src)
                    tags.add(src)
                    count += 1

        self.assertCountEqual(fallbacks, [("buy-go", False), (None, True)])
        self.assertGreaterEqual(count, 50)
        # corrections-page went with /learn/what-docket-got-wrong/, which now redirects.
        missing = BEFORE_TAGS - redirected_tags - tags - {"corrections-page"}
        self.assertFalse(missing, f"lost existing Buy tags: {sorted(missing)}")
        from test_answer_box_1205 import main as check_answer_boxes

        self.assertEqual(check_answer_boxes(), 0)
        print(f"Checked {count} Check Engine Buy links and {len(tags)} preserved source tags.")

    def test_forwarder_is_noindex_and_outside_sitemap(self):
        raw = FORWARDER.read_text(encoding="utf-8")
        self.assertIn('<meta name="robots" content="noindex">', raw)
        for loc in ElementTree.parse(SITE / "sitemap.xml").findall(".//{*}loc"):
            self.assertNotEqual(urlsplit(loc.text).path.rstrip("/"), "/buy")
        self.assertNotRegex(raw.replace(SALE_BAR_TAG + "\n", "", 1), r'<script\b[^>]*\ssrc=')
        self.assertNotIn("plausible(", raw)

    @unittest.skipUnless(NODE, "Node.js is unavailable")
    def test_forwarder_in_node(self):
        raw = FORWARDER.read_text(encoding="utf-8")
        script = re.search(r'<script id="buy-forward">(.*?)</script>', raw, re.S)
        self.assertIsNotNone(script)
        live = {"exp": 2000, "v": {"ref": "amy", "campaign": "q4"}}
        cases = [
            ({"search": "?src=Blog_Post.1"}, {"src": "blog_post.1"}),
            ({"search": "?src=" + "x" * 100}, {"src": "x" * 60}),
            ({"search": "?src=<script>"}, {"src": "script"}),
            ({"search": ""}, {"src": "site-buy"}),
            ({"search": "?src=<>"}, {"src": "site-buy"}),
            ({"search": "?src=a&ct=xyz"}, {"src": "a", "ct": "xyz"}),
            ({"search": "?src=a&ct="}, {"src": "a", "ct": ""}),
            ({"search": "?src=pricing-page&ct=1&sb=27"}, {"src": "pricing-page", "ct": "1", "sb": "27"}),
            ({"search": "?src=a&sb=50"}, {"src": "a"}),
            ({"search": "?src=app-menu"}, {"src": "app-menu"}),
            ({"search": "?" + urlencode({"ct": "A + B & #?"})}, {"src": "site-buy", "ct": "A + B & #?"}),
            ({"affiliate": json.dumps(live)}, {"src": "site-buy", "metadata_ref": "amy", "metadata_campaign": "q4"}),
            ({"affiliate": json.dumps({**live, "exp": 1000})}, {"src": "site-buy"}),
            ({"affiliate": "broken"}, {"src": "site-buy"}),
            ({"affiliate": json.dumps({"exp": 2000, "v": ["amy"]})}, {"src": "site-buy"}),
            ({"storageThrows": True}, {"src": "site-buy"}),
            ({"affiliate": json.dumps({"exp": 2000, "v": {"ref_2": "A + B & #?", "ref-email": "x", "Ref": "x"}})},
             {"src": "site-buy", "metadata_ref_2": "A + B & #?"}),
            ({"landing": "claude-directory"}, {"src": "site-buy", "metadata_landing_source": "claude-directory"}),
            ({"landing": "unknown"}, {"src": "site-buy"}),
            ({"search": "?src=a&metadata_landing_source=reddit"}, {"src": "a", "metadata_landing_source": "reddit"}),
            ({"search": "?metadata_landing_source=unknown"}, {"src": "site-buy"}),
            ({"search": "?metadata_landing_source=reddit",
              "affiliate": json.dumps({"exp": 2000, "v": {"landing_source": "youtube"}})},
             {"src": "site-buy", "metadata_landing_source": "youtube"}),
            ({"search": "?src=//evil.example"}, {"src": "evil.example"}),
            ({"search": "?to=https://evil.example&metadata_ref=forged"}, {"src": "site-buy"}),
        ]
        cases.extend(({"search": f"?src={tag}"}, {"src": tag}) for tag in sorted(BEFORE_TAGS))
        result = subprocess.run([NODE, "-e", r"""
const fs = require('node:fs');
const vm = require('node:vm');
const {script, cases} = JSON.parse(fs.readFileSync(0, 'utf8'));
const outputs = cases.map(({search = '', affiliate = null, storageThrows, landing = null}) => {
  const link = {};
  const replacements = [];
  vm.runInNewContext(script, {
    URLSearchParams,
    Date: {now: () => 1000},
    location: {search, replace: url => replacements.push(url)},
    document: {getElementById: id => id === 'buy-go' ? link : null},
    localStorage: {getItem(key) {
      if (storageThrows) throw new Error('storage blocked');
      return key === 'kc_aff' ? affiliate : null;
    }},
    sessionStorage: {getItem: key => key === 'dk_ls' ? landing : null}
  });
  return {replacements, fallback: link.href};
});
process.stdout.write(JSON.stringify(outputs));
"""], input=json.dumps({"script": script[1], "cases": [case for case, _ in cases]}),
                                text=True, capture_output=True, check=True, timeout=15)
        outputs = json.loads(result.stdout)
        self.assertEqual(len(outputs), len(cases))
        hub = urlsplit(BUY_ENDPOINT)
        for (case, params), output in zip(cases, outputs):
            with self.subTest(case=case):
                self.assertEqual(len(output["replacements"]), 1)
                destination = output["replacements"][0]
                self.assertEqual(output["fallback"], destination)
                url = urlsplit(destination)
                self.assertEqual((url.scheme, url.netloc, url.path, url.fragment),
                                 (hub.scheme, hub.netloc, hub.path, ""))
                self.assertCountEqual(parse_qsl(url.query, keep_blank_values=True), params.items())

    @unittest.skipUnless(NODE, "Node.js is unavailable")
    def test_page_passes_visit_tags_to_checkout_link(self):
        raw = (SITE / "index.html").read_text(encoding="utf-8")
        script = re.search(r'<script id="buy-attribution">(.*?)</script>', raw, re.S)
        self.assertIsNotNone(script)
        subprocess.run([NODE, "-e", r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const script = fs.readFileSync(0, 'utf8');
const href = '/buy/?src=home-hero';
const words = {new: '27% off, only $28.47 until January 31', old: '33% off, only $26.13 until January 31', now: '50% off, only $19.50 until December 24'};
const price = (text, shown = 1) => ({textContent: text, getClientRects: () => ({length: shown})});
// Only a page that shows 27% everywhere a person can see says so. Anything else gets the lower price.
const pages = [[[], ''], [[price(words.now)], ''], [[price(words.old)], ''], [[price(words.new)], '&sb=27'], [[price(words.new + '.'), price(words.old, 0)], '&sb=27'],
  [[price(words.new), price(words.old)], ''], [[price(words.new, 0)], '']];
const cases = [
  ['', null, ''],
  ['?ct=A%20%2B%26', null, ''],
  ['?ct=xyz&ref=chatgpt.com', 'blocked', '&metadata_landing_source=chatgpt'],
  ['?utm_source=unknown', 'claude-directory', '&metadata_landing_source=claude-directory'],
];
for (const [prices, sale] of pages) for (const [search, stored, suffix] of cases) {
  let press;
  const link = {href, closest: () => link,
    get search() {return new URL(this.href, 'https://example.org').search;},
    getAttribute: key => link[key], setAttribute: (key, value) => link[key] = value};
  vm.runInNewContext(script, {
    URLSearchParams, location: {search},
    sessionStorage: {getItem(key) {
      if (stored === 'blocked') throw new Error('storage blocked');
      return key === 'dk_ls' ? stored : null;
    }},
    document: {addEventListener(type, fn) {assert.equal(type, "click"); press = fn;}, querySelectorAll(selector) {
      if (selector.startsWith('[data-checkout-price')) return prices;
      assert.equal(selector, 'a[href^="/buy/?src="]');
      return [link];
    }}
  });
  assert.equal(link.href, href + suffix);
  press({target: link, isTrusted: false});
  assert.equal(link.href, href + suffix);
  press({target: link, isTrusted: true});
  assert.equal(link.href, href + suffix + '&ct=1' + sale);
  press({target: link, isTrusted: true});
  assert.equal(link.href, href + suffix + '&ct=1' + sale);
}
"""], input=script[1], text=True, check=True, timeout=15)


if __name__ == "__main__":
    unittest.main(verbosity=2)
