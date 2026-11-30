#!/usr/bin/env python3
"""Report installer links shown to visitors on the other system."""
from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from posixpath import splitext
import re
from urllib.parse import parse_qs, unquote, urljoin, urlsplit


SITE = Path(__file__).resolve().parent.parent / "site"
INSTALLERS = {".dmg": "mac", ".exe": "windows", ".mcpb": "mcp-bundle"}
DIRECTIONS = {"mac": "Windows to Mac", "windows": "Mac to Windows"}
PAGE_TYPES = ("guide", "comparison", "tool", "home", "download", "pricing", "other")
VOID = set("area base br col embed hr img input link meta param source track wbr".split())
INACTIVE = {"noscript", "template", "script", "style"}
DISPLAY_NONE = re.compile(r"(?:^|;)\s*display\s*:\s*none\s*(?:!important\s*)?(?:;|$)", re.I)
SYSTEM_NAME = re.compile(r"\b(?:mac(?:os)?|intel|windows)\b", re.I)
ALTERNATE_CLASSES = {"mac-alt", "intel-dl"}


def download_target(href: str, page: str) -> str | None:
    """Classify download URLs and return None for ordinary links."""
    if not href.strip() or href.lstrip().startswith("#"):
        return None
    try:
        url = urlsplit(urljoin(page, href))
    except ValueError:
        return None
    if url.scheme not in {"", "http", "https"}:
        return None
    path = unquote(url.path)
    download_route = path == "/dl" or path.startswith("/dl/")
    release_file = "/releases/download/" in path
    if download_route:
        targets = parse_qs(url.query, keep_blank_values=True).get("to")
        if targets is None:
            return "mac"
        try:
            path = unquote(urlsplit(targets[0]).path)
        except ValueError:
            return "other"
    return INSTALLERS.get(splitext(path)[1].lower(), "other" if download_route or release_file else None)


@dataclass
class Element:
    tag: str
    attrs: dict[str, str | None]
    parent: Element | None
    text: list[tuple[Element, str]] | None = None
    link_count: int = 0

    def lineage(self):
        element = self
        while element is not None:
            yield element
            element = element.parent

    def paragraph(self) -> Element | None:
        return next((element for element in self.lineage() if element.tag == "p"), None)


class Downloads(HTMLParser):
    def __init__(self, page: str, raw: str):
        super().__init__()
        self.page = page
        self.current = None
        self.anchors = []
        self.windows_switch = False
        self.forwarder = False
        self.revealed = set()
        self.feed(raw)
        self.close()

    def handle_starttag(self, tag, attrs):
        element = Element(tag, dict(attrs), self.current)
        if tag == "p":
            element.text = []
        elif tag == "a" and "href" in element.attrs:
            paragraph = element.paragraph()
            if paragraph is not None:
                paragraph.link_count += 1
            kind = download_target(element.attrs.get("href") or "", self.page)
            if kind is not None:
                element.text = []
                self.anchors.append((element, kind))
        if tag not in VOID:
            self.current = element

    def handle_endtag(self, tag):
        if self.current is not None:
            for element in self.current.lineage():
                if element.tag == tag:
                    self.current = element.parent
                    break

    def handle_data(self, data):
        if self.current is None:
            return
        if self.current.tag == "script":
            parent = self.current.parent
            if parent is not None and any(element.tag in INACTIVE for element in parent.lineage()):
                return
            if "document.documentElement.classList.add('win')" in data:
                self.windows_switch = True
            if self.current.attrs.get("id") == "dl-forward" and "getElementById('dl-go').href =" in data:
                self.forwarder = True
            # These home sections can open on either system with scripts on.
            if "getElementById('product-hunt-welcome').hidden=false" in data:
                self.revealed.add("product-hunt-welcome")
            if "getElementById('hero-check-next')" in data and "next.hidden = false" in data:
                self.revealed.add("hero-check-next")
            return
        for element in self.current.lineage():
            if element.tag in INACTIVE:
                return
            if element.text is not None:
                element.text.append((self.current, data))
            if element.tag == "p":
                return

    def visible(self, anchor: Element, *, windows: bool) -> bool:
        win_class = windows and self.windows_switch
        for element in anchor.lineage():
            attrs = element.attrs
            if element.tag in INACTIVE or DISPLAY_NONE.search(attrs.get("style") or ""):
                return False
            if "hidden" in attrs and attrs.get("id") not in self.revealed:
                return False
            classes = (attrs.get("class") or "").split()
            # In render.py, dl-win and mac-alt are both shown by the win class.
            if win_class and "dl-mac" in classes:
                return False
            if not win_class and ("dl-win" in classes or "mac-alt" in classes):
                return False
        return True

    def visible_text(self, element: Element, *, windows: bool) -> str:
        return " ".join("".join(
            data for node, data in element.text if self.visible(node, windows=windows)
        ).split())

    def cross_system_links(self):
        for anchor, kind in self.anchors:
            if kind not in DIRECTIONS:
                continue
            # /dl/ rewrites this fallback from the current request before use.
            if self.page == "/dl/" and self.forwarder and anchor.attrs.get("id") == "dl-go":
                continue
            windows = kind == "mac"
            if not self.visible(anchor, windows=windows):
                continue
            label = self.visible_text(anchor, windows=windows)
            paragraph = anchor.paragraph()
            labelled = bool(
                SYSTEM_NAME.search(label)
                or (paragraph is not None and paragraph.link_count == 1
                    and SYSTEM_NAME.search(self.visible_text(paragraph, windows=windows)))
                or any(ALTERNATE_CLASSES.intersection((element.attrs.get("class") or "").split())
                       for element in anchor.lineage())
            )
            yield kind, label or anchor.attrs.get("aria-label") or "No link text", labelled


def page_type(path: str) -> str:
    section = path.split("/", 2)[1]
    if not section:
        return "home"
    if section in {"how-to", "learn", "ai-crawlers", "for"}:
        return "guide"
    if section in {"vs", "best"} or section.startswith("vs-"):
        return "comparison"
    if section == "tools":
        return "tool"
    if section in {"download", "dl"}:
        return "download"
    return "pricing" if section == "pricing" else "other"


def self_test() -> None:
    mac = '<a href="/dl/?to=/setup.dmg">{}</a>'
    windows = '<a href="/dl/?to=/setup.exe">{}</a>'
    switch = "<script>document.documentElement.classList.add('win')</script>"
    fixtures = (
        (mac.format("Try it free"), "mac", "Try it free", False),
        (windows.format("Get the download"), "windows", "Get the download", False),
        (mac.format("Try it free for <strong>Mac</strong>"), "mac", "Try it free for Mac", True),
        (windows.format("Try it free for Windows"), "windows", "Try it free for Windows", True),
        (f'<p><strong>Intel Mac?</strong> {mac.format("Get it")}</p>', "mac", "Get it", True),
        (f'<p>On Windows? <span>{windows.format("Get it")}</span></p>', "windows", "Get it", True),
        (f'<div class="note mac-alt"><span>{mac.format("Get it")}</span></div>', "mac", "Get it", True),
        (f'<p class="intel-dl">{mac.format("Get it")}</p>', "mac", "Get it", True),
        (f'<p>On Windows? <a href="/help/">Help</a> {windows.format("Get it")}</p>',
         "windows", "Get it", False),
        (f'<p>On Mac?</p><p>{mac.format("Get it")}</p>', "mac", "Get it", False),
        (mac.format('Download from the machine <span hidden>for Mac</span>'),
         "mac", "Download from the machine", False),
    )
    for markup, kind, label, labelled in fixtures:
        actual = list(Downloads("/fixture/", switch + markup).cross_system_links())
        assert actual == [(kind, label, labelled)], (markup, actual)

    hidden = (f'<p class="intel-dl dl-mac">{mac.format("Get the Intel version")}</p>'
              f'<p class="dl-win">{windows.format("Get it")}</p>')
    assert not list(Downloads("/fixture/", switch + hidden).cross_system_links())
    forwarder = ('<a id="dl-go" href="/setup.dmg">Continue</a>'
                 '<script id="dl-forward">getElementById(\'dl-go\').href = target</script>')
    assert not list(Downloads("/dl/", forwarder).cross_system_links())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", action="store_true", help="exit 0 even when links leak")
    args = parser.parse_args()
    self_test()
    leaks = defaultdict(dict)
    alternates = defaultdict(set)
    for file in sorted(SITE.rglob("*.html")):
        path = "/" + file.relative_to(SITE).as_posix()
        if file.name == "index.html":
            path = path.removesuffix("index.html")
        category = page_type(path)
        for kind, label, labelled in Downloads(path, file.read_text(encoding="utf-8")).cross_system_links():
            if labelled:
                alternates[category, kind].add(path)
            else:
                leaks[category, kind].setdefault(path, label)

    print("Leaking pages (unlabelled defaults)\n")
    print("| Page type | Pages | Example | Link text | Direction |")
    print("| --- | ---: | --- | --- | --- |")
    leak_totals = dict.fromkeys(DIRECTIONS, 0)
    for category in PAGE_TYPES:
        for kind, direction in DIRECTIONS.items():
            pages = leaks[category, kind]
            if pages:
                example, label = next(iter(pages.items()))
                leak_totals[kind] += len(pages)
                label = label.replace("|", r"\|")
                print(f"| {category} | {len(pages)} | {example} | {label} | {direction} |")
    print(f"\nTotal leaking pages: Windows to Mac {leak_totals['mac']}, Mac to Windows {leak_totals['windows']}")

    print("\nPages with labelled alternates\n")
    print("| Page type | Pages | Direction |")
    print("| --- | ---: | --- |")
    alternate_totals = dict.fromkeys(DIRECTIONS, 0)
    for category in PAGE_TYPES:
        for kind, direction in DIRECTIONS.items():
            count = len(alternates[category, kind])
            if count:
                alternate_totals[kind] += count
                print(f"| {category} | {count} | {direction} |")
    print(f"\nTotal pages with labelled alternates: Windows to Mac {alternate_totals['mac']}, "
          f"Mac to Windows {alternate_totals['windows']}")

    if any(leak_totals.values()):
        print("\nExample paths for leaking pages")
        for category in PAGE_TYPES:
            paths = sorted({path for kind in DIRECTIONS for path in leaks[category, kind]})
            if paths:
                print(f"\n{category}")
                for path in paths[:10]:
                    print(f"- {path}")
    return int(not args.report and any(leak_totals.values()))


if __name__ == "__main__":
    raise SystemExit(main())
