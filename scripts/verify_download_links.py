#!/usr/bin/env python3
"""Check desktop downloads against the published release, independently of the renderer."""
import argparse
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import re

SITE = Path(__file__).resolve().parents[1] / "site"
RELEASE = "https://github.com/mattkerr09/docket-site/releases/download/v1.3.169/"
APP = RELEASE + "Check-Engine-SEO-1.3.169-"
ARM = APP + "arm64.dmg"
INTEL = APP + "x86_64.dmg"
WIN = APP + "x64-setup.exe"
SYSTEM = {ARM: "Mac (Apple silicon)", INTEL: "Mac (Intel)", WIN: "Windows"}
# The extension is a different product format on the same forwarding route.
# Pin each placement and file. A bundle is never valid on an installer button.
EXTENSIONS = {
    "ai-assistants-" + platform.split("-")[0]: (RELEASE + "Docket-1.3.169-" + platform + ".mcpb", label)
    for platform, label in (("macos", "Mac"), ("windows-x64", "Windows"), ("linux-x86_64", "Linux"))
}
ROUTE = re.compile(r"/dl/\?src=([a-z0-9_.-]{1,60})&to=([^&?#]+)")
OTHER = re.compile(r"\b(mac|macos|apple silicon|intel|windows|linux|arm64|x86_64|x64)\b", re.I)


class Downloads(HTMLParser):
    def __init__(self, body, page):
        super().__init__()
        self.page = page
        self.errors = []
        self.links = Counter()
        self.anchor = None
        self.feed(body)
        self.close()
        if self.anchor is not None:
            self.errors.append("unclosed download anchor")

    def handle_starttag(self, tag, attrs):
        if tag != "a" and self.anchor is None:
            return
        fields = dict(attrs)
        if tag == "a":
            href = fields.get("href") or ""
            if not href.startswith("/dl/"):
                if href.startswith("/dl?") or href == "/dl" or (
                        fields.get("data-ev") == "Download" and not href.startswith("https://apps.microsoft.com/")):
                    self.errors.append("invalid download route " + href)
                return
            if self.anchor is not None or len(fields) != len(attrs):
                self.errors.append("nested download or duplicate attributes")
            self.anchor = fields
            self.words = []
            self.hidden = []
        elif self.anchor is not None and tag not in ("br", "img", "wbr", "input"):
            if self.hidden or tag in ("noscript", "style", "script", "template") or "hidden" in fields or re.search(
                    r"display\s*:\s*none|visibility\s*:\s*hidden", fields.get("style") or "", re.I):
                self.hidden.append(tag)

    def handle_data(self, data):
        if self.anchor is not None and not self.hidden:
            self.words.append(data)

    def handle_endtag(self, tag):
        if self.anchor is None:
            return
        if tag == "a":
            self.check(self.anchor, " ".join("".join(self.words).split()))
            self.anchor = None
        elif self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()

    def check(self, attrs, label):
        href = attrs["href"]
        self.links[href] += 1
        # HTMLParser decodes entities. The forwarder requires a final, raw
        # target, so do not normalize percent escapes or discard duplicates.
        match = ROUTE.fullmatch(href)
        if not match:
            self.errors.append("expected one src and one final raw to in " + href)
            return
        src, target = match.groups()
        if attrs.get("data-ev") != "Download" or attrs.get("data-ev-button") != src:
            self.errors.append(f"{src} has a missing or mismatched Download event")
        if self.page == "/ai-assistants/" and src in EXTENSIONS:
            if (target, label) != EXTENSIONS[src]:
                self.errors.append(f"{src} has the wrong extension or label")
            return
        expected = WIN if src.endswith(("-win", "-windows")) else INTEL if src.endswith("-intel") else ARM
        if target != expected:
            self.errors.append(f"{src} expected {expected}, found {target}")
        system = SYSTEM[expected]
        for field, value in (("text", label), ("aria-label", attrs.get("aria-label") or "")):
            prefix, found, suffix = value.partition(system)
            if (not found or not prefix.endswith(" ") or OTHER.search(prefix)
                    or (suffix and (expected != WIN or suffix != " installer"))):
                self.errors.append(f"{src} {field} must name only {system}, found {value!r}")
        if attrs.get("aria-label") != label:
            self.errors.append(f"{src} visible and accessible labels differ")


def live_errors(path, body):
    actual = Downloads(body, path)
    file = SITE / path.lstrip("/")
    if path.endswith("/"):
        file /= "index.html"
    expected = Downloads(file.read_text(encoding="utf-8"), path)
    if actual.links != expected.links:
        actual.errors.append("download placements differ from build")
    return [f"{path}: {error}" for error in actual.errors]


def self_test():
    good = (f'<a href="/dl/?src=vs-page-mac&amp;to={ARM}" data-ev="Download" '
            'data-ev-button="vs-page-mac" aria-label="Download for Mac (Apple silicon)">'
            '<strong>Download for Mac (Apple silicon)</strong></a>')
    intel = good.replace(ARM, INTEL).replace("Apple silicon", "Intel").replace("page-mac", "page-intel")
    win = good.replace(ARM, WIN).replace("Mac (Apple silicon)", "Windows").replace("page-mac", "page-win")
    controls = {
        "swapped Mac": good.replace(ARM, INTEL),
        "swapped Intel": intel.replace(INTEL, ARM),
        "wrong Windows": win.replace(WIN, ARM),
        "wrong version": good.replace("1.3.169", "1.3.168"),
        "duplicate to": good.replace(ARM, ARM + "&to=" + ARM),
        "duplicate src": good.replace("&amp;", "&src=other&amp;"),
        "missing target": good.replace("&amp;to=" + ARM, ""),
        "missing label": good.replace("aria-label", "title"),
        "missing text": re.sub("<strong>.*?</strong>", "", good),
        "concealed label": good.replace("<strong>", '<strong style="display:none">'),
        "stale accessible label": good.replace("Apple silicon", "Intel", 1),
        "encoded target": good.replace("https:", "https%3A"),
        "missing route": good.replace("/dl/", "/download/"),
        "hidden chip": good.replace("silicon)</strong>", "<noscript>silicon)</noscript></strong>"),
        "mixed label": good.replace("Download for", "Intel download for"),
        "missing event": good.replace('data-ev="Download"', ""),
        "wrong button": good.replace('button="vs-page-mac"', 'button="other"'),
    }
    valid = Downloads(good + intel + win, "/")
    if valid.errors or len(valid.links) != 3:
        raise SystemExit(f"valid controls failed {valid.errors}")
    for name, markup in controls.items():
        if not Downloads(markup, "/").errors:
            raise SystemExit(f"accepted {name}")
    for src, (target, label) in EXTENSIONS.items():
        link = (f'<a href="/dl/?src={src}&amp;to={target}" data-ev="Download" '
                f'data-ev-button="{src}">{label}</a>')
        if Downloads(link, "/ai-assistants/").errors or not Downloads(link, "/").errors:
            raise SystemExit(f"extension placement gate failed for {src}")
        if not Downloads(link.replace(target, ARM), "/ai-assistants/").errors:
            raise SystemExit(f"accepted an installer on {src}")
    print(f"Accepted three installers and rejected {len(controls)} bad links")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    if parser.parse_args().self_test:
        self_test()
        return 0
    pages = sorted(SITE.rglob("*.html"))
    count = failed = 0
    for file in pages:
        path = "/" + file.relative_to(SITE).as_posix().removesuffix("index.html")
        scan = Downloads(file.read_text(encoding="utf-8"), path)
        count += sum(scan.links.values())
        if scan.errors:
            failed += 1
            print(path, *scan.errors, sep="\n  ")
    print(f"{count} download links on {len(pages)} pages, {failed} failing pages")
    return int(not count or failed != 0)


if __name__ == "__main__":
    raise SystemExit(main())
