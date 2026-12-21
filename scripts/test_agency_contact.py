"""The one-site limit leads to Contact even without scripts or the footer."""
from pathlib import Path
from unittest.mock import patch

from articles import pages
import render


SITE = Path(__file__).resolve().parents[1] / "site"
NAME = "Ask us about auditing several client sites"


def test_agency_enquiry_next_to_limit():
    with patch.object(pages, "render") as render_page:
        pages.for_agencies()
    checked_in = (SITE / "for/agencies/index.html").read_text(encoding="utf-8")
    built = checked_in.split("<article>", 1)[1].split("</article>", 1)[0]
    for article in (render_page.call_args.kwargs["body"], built):
        assert article.count('href="/contact/"') == 1
        # A plain anchor keeps the visible name, native tab order and normal wrapping.
        after_limit = article.split("audits one site at a time", 1)[1].split("</p>", 1)[1]
        before_buttons = after_limit.split('<div class="buy-block compact">', 1)[0]
        assert before_buttons.strip() == f'<p><a href="/contact/">{NAME}</a></p>'
        assert "<form" not in article and "data-interest" not in article


def test_contact_destination():
    contact = (SITE / "contact/index.html").read_text(encoding="utf-8")
    article = contact.split("<article>", 1)[1].split("</article>", 1)[0]
    assert "<h1>Contact</h1>" in article
    assert f'href="mailto:{render.SUPPORT_EMAIL}"' in article
