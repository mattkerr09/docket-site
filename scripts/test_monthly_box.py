#!/usr/bin/env python3
"""The monthly-update form is on the front page and the pricing page, sends only the address, and the privacy page says so."""
from html.parser import HTMLParser
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
ENDPOINT = "https://kerr-subscribe.kerrco.workers.dev/monthly"


class Forms(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms, self.current = [], None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form" and "data-monthly" in attrs:
            self.current = {"form": attrs, "fields": [], "links": []}
            self.forms.append(self.current)
        elif self.current and tag == "input":
            self.current["fields"].append((attrs.get("name"), attrs.get("type")))
        elif self.current and tag == "a":
            self.current["links"].append(attrs.get("href"))

    def handle_endtag(self, tag):
        if tag == "form":
            self.current = None


for page in ("index.html", "pricing/index.html"):
    parser = Forms()
    parser.feed((SITE / page).read_text(encoding="utf-8"))
    assert len(parser.forms) == 1, f"{page}: {len(parser.forms)} monthly forms, expected 1"
    form = parser.forms[0]
    assert form["form"]["method"] == "post" and form["form"]["action"] == ENDPOINT, f"{page}: the form posts elsewhere"
    assert form["fields"] == [("email", "email"), ("website", "text")], f"{page}: fields are {form['fields']}"
    assert "/legal/privacy/" in form["links"], f"{page}: no privacy link in the form"

privacy = " ".join((SITE / "legal/privacy/index.html").read_text(encoding="utf-8").split())
for words in ("A form for one email a month is written into the front page and the pricing page",
              "keeps the address, this site's name and the date", "deleted after three months", "one-click unsubscribe"):
    assert words in privacy, f"the privacy page no longer says: {words}"
print("monthly form: on both pages, sends only the address, and the privacy page says what is kept")
