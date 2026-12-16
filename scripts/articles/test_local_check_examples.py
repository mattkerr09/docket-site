"""Replay the two check examples on local HTML, without a server or browser."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app_path

app_path.on_path()
from seo_engine import __version__
from seo_engine.checks import brand, security
from seo_engine.crawler import CrawlResult
from seo_engine.extract import Response, extract
from seo_engine.models import SiteContext


def site(documents):
    origin = "https://workshop.test"
    context = SiteContext(start_url=origin + "/", origin=origin, final_origin=origin, https=True)
    pages = []
    for path, description, tags in documents:
        source = (f'<!doctype html><html lang="en"><head><title>{path}</title>'
                  f'<meta name="description" content="{description}"></head>'
                  f'<body><main><h1>{path}</h1><p>{description}</p>{tags}</main></body></html>')
        url = origin + path
        response = Response(url, 200, {"content-type": "text/html"}, source.encode(), 0, 0, [url])
        pages.append(extract(response))
    audit = security.AuditContext(CrawlResult(pages=pages, site=context), context, pages)
    assert len(audit.indexable) == len(documents) and audit.prose_language_supported
    return audit


def test_mixed_content():
    def run(script, image):
        menu = f'<script src="{script}://static.test/menu.js"></script>'
        banner = f'<img src="{image}://static.test/banner.jpg" alt="Workshop">'
        audit = site([("/", "Home", menu + banner), ("/gallery/", "Gallery", banner),
                      ("/contact/", "Contact", banner.replace("http:", "https:"))])
        results = [(f.severity.name, f.count, [u.split(".test")[1] for u in f.urls])
                   for f in security.mixed_content(audit)]
        print(script, image, results)
        return results

    assert run("http", "http") == [("HIGH", 1, ["/"]), ("MEDIUM", 1, ["/gallery/"])]
    assert run("https", "http") == [("MEDIUM", 2, ["/", "/gallery/"])]
    assert run("https", "https") == []


def test_positioning():
    descriptions = [
        "Mend a flat tire.", "Adjust loose brakes.", "Replace a worn chain.",
        "Straighten a bent wheel.", "Fit a new saddle.", "Align the gears.",
        "Tighten a rattling rack.", "Check the lights.",
    ]

    def run(prefix, count):
        docs = [(f"/{i}/", (prefix if i < count else "") + text, "")
                for i, text in enumerate(descriptions)]
        findings = [(f.title, f.severity.name, f.count) for f in brand.positioning(site(docs))]
        print(prefix, count, findings)
        return findings

    warning = [("No consistent message across your pages", "MEDIUM", 8)]
    assert run("", 0) == warning
    assert run("Bike repairs. ", 2) == warning
    assert run("Bike repairs. ", 3) == []
    assert run("Bike. ", 3) == warning
    assert run("Bike. ", 4) == []


if __name__ == "__main__":
    print("Check Engine", __version__)
    test_mixed_content()
    test_positioning()
