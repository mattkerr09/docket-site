"""Every "Read next" row is on its built page, links to a page that exists and can be in Google, and never to itself."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
from read_next import NEXT

SITE = Path(__file__).resolve().parents[1] / "site"
for (cat, slug), rows in NEXT.items():
    page = (SITE / cat / slug / "index.html").read_text()
    assert page.count('class="wrap read-next"') == 1, (cat, slug)
    assert 'name="robots" content="noindex' not in page, (cat, slug)
    assert len({r[0] for r in rows}) == len(rows), (cat, slug)
    for href, name, _ in rows:
        assert href != f"/{cat}/{slug}/", href
        target = (SITE / href.strip("/") / "index.html").read_text()
        assert 'name="robots" content="noindex' not in target, href
        assert f'<a href="{href}">{name}</a>' in page, (cat, slug, href)
print(f"ok: {len(NEXT)} pages")
