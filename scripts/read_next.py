"""Two or three pages worth reading after this one, picked by hand.

The buying guides and the pages for one kind of reader had two to six links each from inside other pages, and Search Console
listed eight of them as found but not in Google (21 December 2026). Each row below is a page where the next question really is
the one the linked page answers. A page is never sent to itself, and every address has to exist (test_read_next.py).
"""
NO_SUB = ("/best/seo-audit-software-no-subscription/", "SEO audit software with no monthly subscription", "seven tools you pay for once")
WINDOWS = ("/best/seo-crawler-for-windows/", "Desktop SEO crawlers for Windows", "nine of them, with prices and a timed test")
FREELANCE = ("/for/freelancers/", "Audit a client's website before the first call", "what to check and how to explain it")
LOCAL = ("/for/local-businesses/", "Small business website audit", "ten fixes an owner can make")
SHOP = ("/for/ecommerce/", "What 10 real online shops got wrong", "the faults we measured, and which matter most")
LLMS = ("/tools/llms-txt-generator/", "Free llms.txt generator", "write the file for your own site")
CONSOLE = ("/vs/google-search-console/", "Check Engine and Google Search Console", "what only Google can tell you, and what it leaves out")
ANY = ("/audit-any-website/", "How to audit any website yourself", "from the first crawl to the report")
AGENCY = ("/for/agencies/", "White-label SEO audits for agencies", "your name and logo on the report")
SEOMATOR = ("/vs/seomator-alternative/", "Check Engine and SEOmator", "a tracking platform beside an installed app")
MAC = ("/mac-seo-audit-tool/", "The best SEO audit tools for Mac, compared", "eight of them, with prices and refund terms")
BUMBLE = ("/vs/bumblecrawl-alternative/", "Check Engine and BumbleCrawl", "two desktop crawlers on price, limits and reports")

NEXT = {
    ("vs", "ahrefs-site-audit-alternative"): (NO_SUB, SEOMATOR),
    ("vs", "bumblecrawl-alternative"): (WINDOWS, NO_SUB),
    ("vs", "contentking-vs-se-ranking"): (NO_SUB, SEOMATOR),
    ("vs", "crawler-sh-alternative"): (BUMBLE, WINDOWS),
    ("vs", "crawlraven-alternative"): (BUMBLE, WINDOWS),
    ("vs", "google-search-console"): (ANY, LOCAL),
    ("vs", "jetoctopus-alternative"): (NO_SUB, BUMBLE),
    ("vs", "lighthouse-alternative"): (ANY, SEOMATOR),
    ("vs", "screaming-frog-alternative"): (WINDOWS, NO_SUB, BUMBLE),
    ("vs", "screaming-frog-vs-semrush"): (NO_SUB, WINDOWS),
    ("vs", "scrutiny-alternative"): (MAC, BUMBLE, NO_SUB),
    ("vs", "se-ranking-vs-screaming-frog"): (NO_SUB, WINDOWS),
    ("vs", "semrush-site-audit-alternative"): (NO_SUB, SEOMATOR),
    ("vs", "seomator-alternative"): (NO_SUB, FREELANCE),
    ("vs", "seoptimer-alternative"): (SEOMATOR, AGENCY),
    ("vs", "sitebulb-alternative"): (MAC, WINDOWS, BUMBLE),
    ("vs", "sitebulb-vs-jetoctopus"): (WINDOWS, NO_SUB),
    ("vs", "sitechecker-alternative"): (NO_SUB, SEOMATOR),
    ("best", "free-seo-audit-tools"): (ANY, SEOMATOR),
    ("best", "screaming-frog-alternatives"): (BUMBLE, WINDOWS),
    ("best", "seo-crawler-for-windows"): (MAC, BUMBLE, NO_SUB),
    ("learn", "seo-audit"): (ANY, LOCAL, FREELANCE),
    ("learn", "seo-audit-report"): (FREELANCE, AGENCY),
    ("learn", "index-coverage"): (CONSOLE, ANY),
    ("learn", "domain-authority-without-a-subscription"): (NO_SUB,),
    ("learn", "audit-tool-accuracy"): (WINDOWS, SEOMATOR),
    ("learn", "conversion-audit"): (LOCAL, FREELANCE),
    ("learn", "priority-model"): (ANY, AGENCY),
    ("how-to", "find-broken-links-and-seo-problems"): (ANY, WINDOWS),
    ("how-to", "fix-inconsistent-name-address-phone"): (LOCAL,),
    ("how-to", "fix-phone-links-that-will-not-dial"): (LOCAL,),
    ("how-to", "fix-your-money-pages-first"): (SHOP, LOCAL, FREELANCE),
    ("how-to", "outrank-a-bigger-competitor"): (LOCAL, ANY),
    ("how-to", "javascript-seo-audit"): (WINDOWS, ANY),
    ("how-to", "fix-structured-data-that-does-not-match-the-page"): (SHOP,),
    ("learn", "what-is-a-sitemap"): (CONSOLE,),
    ("how-to", "traffic-drop-after-november-2026-core-update"): (CONSOLE, ANY),
    ("how-to", "fix-ai-crawler-access"): (LLMS,),
    ("learn", "what-is-llms-txt"): (LLMS,),
    ("learn", "ai-search-visibility"): (LLMS,),
    ("how-to", "content-audit"): (ANY, FREELANCE),
}


def read_next(cat: str, slug: str) -> str:
    rows = NEXT.get((cat, slug), ())
    if not rows:
        return ""
    items = "".join(f'<li><a href="{href}">{name}</a>: {why}.</li>' for href, name, why in rows)
    return f'<div class="wrap read-next"><h2>Read next</h2><ul>{items}</ul></div>'
