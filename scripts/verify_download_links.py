#!/usr/bin/env python3
"""Check desktop downloads against the published release, independently of the renderer."""
import argparse
from collections import Counter
from html.parser import HTMLParser
import json
from pathlib import Path
import re

import facts

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
try:
    _DATA = json.loads((ROOT / "data" / "download.json").read_text(encoding="utf-8"))
    VERSION = _DATA["version"]
    #: Windows can stay on its last release after a Mac-only one, and collect_updater.py records which.
    WIN_VERSION = _DATA.get("win_version") or VERSION
except (OSError, ValueError, KeyError, TypeError) as exc:
    raise SystemExit(f"Cannot read version from data/download.json: {exc}") from exc
if not all(isinstance(v, str) and re.fullmatch(r"1\.3\.[0-9]+", v) for v in (VERSION, WIN_VERSION)):
    raise SystemExit("data/download.json version must match 1.3.<digits>")

RELEASE = f"https://github.com/mattkerr09/docket-site/releases/download/v{VERSION}/"
APP = RELEASE + f"Check-Engine-SEO-{VERSION}-"
ARM = APP + "arm64.dmg"
INTEL = APP + "x86_64.dmg"
WIN_RELEASE = f"https://github.com/mattkerr09/docket-site/releases/download/{facts.win_tag(_DATA)}/"
WIN = WIN_RELEASE + f"Check-Engine-SEO-{WIN_VERSION}-x64-setup.exe"
SYSTEM = {ARM: "Mac (Apple silicon)", INTEL: "Mac (Intel)", WIN: "Windows"}
# The extension is a different product format on the same forwarding route.
# Pin each placement and file. A bundle is never valid on an installer button.
EXTENSIONS = {
    "ai-assistants-" + platform.split("-")[0]: (
        (WIN_RELEASE + f"Docket-{WIN_VERSION}-{platform}.mcpb" if platform.startswith("windows")
         else RELEASE + f"Docket-{VERSION}-{platform}.mcpb"), label)
    for platform, label in (("macos", "Mac"), ("windows-x64", "Windows"), ("linux-x86_64", "Linux"))
}
HUB = "https://kerr-affiliate-hub.kerrco.workers.dev/dl/docket?src=site-dl&to="
HUB_LABELS = {target: f"Download for {system}" for target, system in SYSTEM.items()}
HUB_LABELS.update({target: f"Download the Claude Desktop extension for {system}"
                   for target, system in EXTENSIONS.values()})
ROUTE = re.compile(r"/dl/\?src=([a-z0-9_.-]{1,60})&to=([^&?#]+)")
# The home page lists the two chips under "Mac" or "Choose your Mac chip", so each link there shows the chip alone.
# The spoken name still says what it downloads and holds the words on screen.
HOME_CHIPS = {ARM: ("Apple silicon", "Download for Mac (Apple silicon)"), INTEL: ("Intel Mac", "Download for Intel Mac")}
OTHER = re.compile(r"\b(mac|macos|apple silicon|intel|windows|linux|arm64|x86_64|x64)\b", re.I)


class Downloads(HTMLParser):
    def __init__(self, body, page):
        super().__init__()
        self.page = page
        self.errors = []
        self.links = Counter()
        self.anchor = None
        self.choice_depth = 0
        self.choices = Counter()
        self.retries = []
        self.in_forwarder = False
        self.forwarder = []
        self.feed(body)
        self.close()
        if self.anchor is not None:
            self.errors.append("unclosed download anchor")
        if page == "/download/" and "win_tag" in _DATA:
            for folder in {RELEASE, WIN_RELEASE}:
                if not self.links[folder + "SHA256SUMS"]:
                    self.errors.append(f"missing checksum link {folder}SHA256SUMS")
        if page == "/dl/":
            if self.choices != Counter(HUB_LABELS.keys()):
                self.errors.append("dl-choices must offer each release file once")
            if self.retries != [ARM]:
                self.errors.append("expected one dl-go link to the Apple silicon installer")
            self.check_retry("".join(self.forwarder))
            if "win_tag" in _DATA:
                # The fallback choices and Retry labels can be right while the
                # script still rejects the new URL or defaults to an old installer.
                targets = re.findall(r'<script type="application/json" id="dl-targets">(.*?)</script>', body, re.S)
                try:
                    urls = json.loads(targets[0]) if len(targets) == 1 else None
                    valid = isinstance(urls, list) and Counter(urls) == Counter(HUB_LABELS.keys())
                except (TypeError, ValueError):
                    valid = False
                if not valid or f"var windows = {json.dumps(WIN)};" not in "".join(self.forwarder):
                    self.errors.append("wrong dl-targets or Windows default")

    def check_retry(self, script):
        maps = re.findall(r"\bvar\s+labels\s*=\s*(\{.*?\})\s*;", script, re.S)
        if len(maps) != 1:
            self.errors.append("expected one labels map in dl-forward")
            return
        try:
            pairs = json.loads(maps[0], object_pairs_hook=list)
        except ValueError:
            self.errors.append("invalid labels map in dl-forward")
            return
        labels = dict(pairs)
        if len(labels) != len(pairs):
            self.errors.append("duplicate target in dl-forward labels")
        for target in labels.keys() | HUB_LABELS.keys():
            if target not in HUB_LABELS or labels.get(target) != HUB_LABELS[target]:
                self.errors.append(f"wrong Retry label for {target}: {labels.get(target)!r}")

    def is_hub_link(self, attrs):
        return self.page == "/dl/" and (self.choice_depth > 0 or attrs.get("id") == "dl-go")

    def handle_starttag(self, tag, attrs):
        if self.page == "/dl/":
            if tag == "div" and (self.choice_depth or dict(attrs).get("id") == "dl-choices"):
                self.choice_depth += 1
            if tag == "script":
                self.in_forwarder = dict(attrs).get("id") == "dl-forward"
        if tag != "a" and self.anchor is None:
            return
        fields = dict(attrs)
        if tag == "a":
            href = fields.get("href") or ""
            if self.page == "/download/" and "win_tag" in _DATA and href.endswith("/SHA256SUMS"):
                self.links[href] += 1
                if href not in {RELEASE + "SHA256SUMS", WIN_RELEASE + "SHA256SUMS"}:
                    self.errors.append("unexpected checksum link " + href)
            if not href.startswith("/dl/") and not self.is_hub_link(fields):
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
        if self.in_forwarder:
            self.forwarder.append(data)
        if self.anchor is not None and not self.hidden:
            self.words.append(data)

    def handle_endtag(self, tag):
        if tag == "div" and self.choice_depth:
            self.choice_depth -= 1
        if tag == "script":
            self.in_forwarder = False
        if self.anchor is None:
            return
        if tag == "a":
            self.check(self.anchor, " ".join("".join(self.words).split()))
            self.anchor = None
        elif self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()

    def check(self, attrs, label):
        href = attrs.get("href") or ""
        self.links[href] += 1
        if self.is_hub_link(attrs):
            target = href.removeprefix(HUB)
            if not href.startswith(HUB) or target not in HUB_LABELS:
                self.errors.append("invalid hub download " + href)
                return
            if self.choice_depth:
                self.choices[target] += 1
            else:
                self.retries.append(target)
            for field, value in (("text", label), ("aria-label", attrs.get("aria-label"))):
                if value != HUB_LABELS[target]:
                    self.errors.append(f"{target} {field} expected {HUB_LABELS[target]!r}, found {value!r}")
            return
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
        if self.page == "/" and expected in HOME_CHIPS:
            if (label, attrs.get("aria-label")) != HOME_CHIPS[expected]:
                self.errors.append(f"{src} must read {HOME_CHIPS[expected]}, found {(label, attrs.get('aria-label'))}")
            return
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
    if (not RELEASE.endswith(f"/v{VERSION}/") or not APP.endswith(f"Check-Engine-SEO-{VERSION}-")
            or any(not url.startswith((RELEASE + f"Docket-{VERSION}-", WIN_RELEASE + f"Docket-{WIN_VERSION}-")) for url, _ in EXTENSIONS.values())):
        raise SystemExit(f"download URLs must use version {VERSION} from data/download.json")
    patch = int(VERSION.rsplit(".", 1)[1])
    wrong_version = f"1.3.{patch - 1 if patch else 1}"
    good = (f'<a href="/dl/?src=vs-page-mac&amp;to={ARM}" data-ev="Download" '
            'data-ev-button="vs-page-mac" aria-label="Download for Mac (Apple silicon)">'
            '<strong>Download for Mac (Apple silicon)</strong></a>')
    intel = good.replace(ARM, INTEL).replace("Apple silicon", "Intel").replace("page-mac", "page-intel")
    win = good.replace(ARM, WIN).replace("Mac (Apple silicon)", "Windows").replace("page-mac", "page-win")
    controls = {
        "swapped Mac": good.replace(ARM, INTEL),
        "swapped Intel": intel.replace(INTEL, ARM),
        "wrong Windows": win.replace(WIN, ARM),
        "wrong Windows version": win.replace(WIN_VERSION, "1.3.1"),
        "wrong version": good.replace(VERSION, wrong_version),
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
    valid = Downloads(good + intel + win, "/vs/")
    if valid.errors or len(valid.links) != 3:
        raise SystemExit(f"valid controls failed {valid.errors}")
    for name, markup in controls.items():
        if not Downloads(markup, "/vs/").errors:
            raise SystemExit(f"accepted {name}")
    chips = {target: (f'<a href="/dl/?src=home{end}&amp;to={target}" data-ev="Download" data-ev-button="home{end}" '
                      f'aria-label="{spoken}">{shown}</a>')
             for (target, (shown, spoken)), end in zip(HOME_CHIPS.items(), ("", "-intel"))}
    if Downloads("".join(chips.values()) + win, "/").errors:
        raise SystemExit("valid home page chips failed")
    for name, markup, page in (
            ("a bare chip name off the home page", chips[ARM], "/vs/"),
            ("swapped home chips", chips[ARM].replace(ARM, INTEL), "/"),
            ("the wrong chip name", chips[ARM].replace(">Apple silicon<", ">Intel Mac<"), "/"),
            ("the wrong spoken chip", chips[INTEL].replace("for Intel Mac", "for Mac (Apple silicon)"), "/"),
            ("an old file on the home page", chips[ARM].replace(VERSION, wrong_version), "/"),
            ("a chip with no event", chips[ARM].replace('data-ev="Download"', ""), "/")):
        if not Downloads(markup, page).errors:
            raise SystemExit(f"accepted {name}")
    for src, (target, label) in EXTENSIONS.items():
        link = (f'<a href="/dl/?src={src}&amp;to={target}" data-ev="Download" '
                f'data-ev-button="{src}">{label}</a>')
        if Downloads(link, "/ai-assistants/").errors or not Downloads(link, "/").errors:
            raise SystemExit(f"extension placement gate failed for {src}")
        if not Downloads(link.replace(target, ARM), "/ai-assistants/").errors:
            raise SystemExit(f"accepted an installer on {src}")

    def choice_page(choices, retry, labels):
        return (f'<div id="dl-choices">{choices}</div>{retry}'
                f'<script type="application/json" id="dl-targets">{json.dumps(list(labels))}</script>'
                f'<script id="dl-forward">var windows = {json.dumps(WIN)}; var labels = {json.dumps(labels)};</script>')

    def choice_links(labels):
        return "".join(f'<a href="{HUB}{target}" aria-label="{label}">{label}</a>'
                       for target, label in labels.items())

    choices = choice_links(HUB_LABELS)
    retry = f'<a id="dl-go" href="{HUB}{ARM}" aria-label="{HUB_LABELS[ARM]}">{HUB_LABELS[ARM]}</a>'
    swapped = {**HUB_LABELS, ARM: HUB_LABELS[INTEL], INTEL: HUB_LABELS[ARM]}
    failures = {
        "swapped /dl/ choices": choice_page(choice_links(swapped), retry, HUB_LABELS),
        "wrong choice aria-label": choice_page(choices.replace("Apple silicon", "Intel", 1), retry, HUB_LABELS),
        "wrong choice text": choice_page(choices.replace("silicon)</a>", "silicon) Intel</a>"), retry, HUB_LABELS),
        "wrong static Retry": choice_page(choices, retry.replace("Apple silicon", "Intel"), HUB_LABELS),
        "wrong runtime Retry": choice_page(choices, retry, swapped),
        "missing choices": choice_page("", retry, HUB_LABELS),
        "missing Retry": choice_page(choices, "", HUB_LABELS),
        "empty labels": choice_page(choices, retry, {}),
    }
    for name, markup in failures.items():
        if not Downloads(markup, "/dl/").errors:
            raise SystemExit(f"accepted {name}")
    forwarder = Downloads(choice_page(choices, retry, HUB_LABELS), "/dl/")
    if forwarder.errors or sum(forwarder.links.values()) != 7:
        raise SystemExit(f"valid /dl/ controls failed {forwarder.errors}")
    print(f"Accepted three installers and seven hub links, rejected {len(controls)} bad links "
          f"and {len(failures)} bad /dl/ pages including swapped choices")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    if parser.parse_args().self_test:
        self_test()
        return 0
    pages = sorted(SITE.rglob("*.html"))
    count = failed = 0
    if SITE / "dl/index.html" not in pages:
        print("missing /dl/ page")
        failed += 1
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
