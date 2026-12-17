#!/usr/bin/env python3
"""No page may publish the names of our own teams, rules or reviews in its head.

The stylesheet is inlined into every page, and its comments used to say who asked for a change and under which
rule. A visitor reads that in the page source. Pages are now written with the comments taken out of the head
(`render.bare_css`); this test reads every built page and fails if any of three internal strings is still there.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from render import SITE, bare_css  # noqa: E402

INTERNAL = (
    ("Article Studio", re.compile(r"Article Studio")),
    ("RULES ", re.compile(r"RULES ")),
    ("CEO", re.compile(r"\bCEO\b")),
)


def leaks(html: str) -> list[str]:
    head = html.partition("</head>")[0]
    return [name for name, pattern in INTERNAL if pattern.search(head)]


def main() -> None:
    # The checker catches what it is for, and the stripper removes it.
    planted = (
        "<html><head><style>.a{color:red} /* rule 77 (Article Studio, 23 Nov) */ .b{margin:0}\n"
        "/* the CEO said so\n   and RULES 12 too */</style></head><body><script>/* kept */</script></body></html>"
    )
    assert leaks(planted) == ["Article Studio", "RULES ", "CEO"], leaks(planted)
    clean = bare_css(planted)
    assert leaks(clean) == [], clean
    assert ".a{color:red}" in clean and ".b{margin:0}" in clean, "the rules themselves must survive"
    assert "/* kept */" in clean, "only the head is touched"
    assert bare_css(clean) == clean

    pages = sorted(SITE.rglob("*.html"))
    assert pages, f"no built pages under {SITE}"
    bad = {}
    for page in pages:
        found = leaks(page.read_text(encoding="utf-8", errors="replace"))
        if found:
            bad[str(page.relative_to(SITE))] = found
    assert not bad, f"{len(bad)} pages publish internal names in their head, for example {dict(list(bad.items())[:3])}"
    print(f"No internal names in the head of any of {len(pages)} built pages.")


if __name__ == "__main__":
    main()
