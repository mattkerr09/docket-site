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
    label: list[str] | None = None

    def lineage(self):
        element = self
        while element is not None:
            yield element
            element = element.parent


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
        if tag == "a":
            kind = download_target(element.attrs.get("href") or "", self.page)
            if kind is not None:
                element.label = []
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
            if element.tag == "a":
                if element.label is not None:
                    element.label.append(data)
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

    def leaks(self):
        for anchor, kind in self.anchors:
            if kind not in DIRECTIONS:
                continue
            # /dl/ rewrites this fallback from the current request before use.
            if self.page == "/dl/" and self.forwarder and anchor.attrs.get("id") == "dl-go":
                continue
            if self.visible(anchor, windows=kind == "mac"):
                label = " ".join("".join(anchor.label).split())
                yield kind, label or anchor.attrs.get("aria-label") or "No link text"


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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", action="store_true", help="exit 0 even when links leak")
    args = parser.parse_args()
    groups = defaultdict(dict)
    for file in sorted(SITE.rglob("*.html")):
        path = "/" + file.relative_to(SITE).as_posix()
        if file.name == "index.html":
            path = path.removesuffix("index.html")
        for kind, label in Downloads(path, file.read_text(encoding="utf-8")).leaks():
            groups[page_type(path), kind].setdefault(path, label)

    print("| Page type | Pages | Example | Link text | Direction |")
    print("| --- | ---: | --- | --- | --- |")
    totals = dict.fromkeys(DIRECTIONS, 0)
    for category in PAGE_TYPES:
        for kind, direction in DIRECTIONS.items():
            pages = groups.get((category, kind))
            if pages:
                example, label = next(iter(pages.items()))
                totals[kind] += len(pages)
                label = label.replace("|", r"\|")
                print(f"| {category} | {len(pages)} | {example} | {label} | {direction} |")
    print(f"Total leaking pages: Windows to Mac {totals['mac']}, Mac to Windows {totals['windows']}")
    return int(not args.report and any(totals.values()))


if __name__ == "__main__":
    raise SystemExit(main())
