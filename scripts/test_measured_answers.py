#!/usr/bin/env python3
"""Check measured answers against the current built pages and their sources."""
from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import urlsplit

from test_thank_you_review_ask import sale_copy_allowance


ROOT = Path(__file__).resolve().parent.parent
SOURCE = '/vs/screaming-frog-alternative/'
PAGES = {
    'mac-seo-audit-tool/index.html': (
        'scripts/articles/mac_options.py', 'recorded free audit',
        ('4 pages in 12 seconds',),
    ),
    'best/screaming-frog-alternatives/index.html': (
        'scripts/articles/sf_alternatives.py', 'published free audit',
        ('4 pages', '9 problems'),
    ),
    'vs/ahrefs-site-audit-alternative/index.html': (
        'scripts/articles/comparisons.py', 'recorded free audit',
        ('4 pages', '9 problems'),
    ),
}
FAQ_ROW = re.compile(r'<details class="faq-item"><summary><h3>(.*?)</h3></summary><p>(.*?)</p></details>', re.S)
ANSWER = re.compile(r'<p id="measured-answer">(.*?)</p>', re.S)
NUMBER = re.compile(r'(?<![\w.])\d+(?:[,.]\d+)*(?:%)?(?![\w.])')


class Visible(HTMLParser):
    def __init__(self, raw):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.links = []
        self.link = None
        self.hidden = []
        self.feed(raw)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in {'head', 'script', 'style', 'template', 'noscript'}:
            self.hidden.append(tag)
        if self.hidden:
            return
        if tag in {'p', 'div', 'li', 'td', 'th', 'br', 'h1', 'h2', 'h3'}:
            self.parts.append(' ')
        if tag == 'a':
            self.link = [attrs, []]
            self.links.append(self.link)

    def handle_endtag(self, tag):
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if tag == 'a':
            self.link = None
        if tag in {'p', 'div', 'li', 'td', 'th', 'h1', 'h2', 'h3'}:
            self.parts.append(' ')

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)
            if self.link is not None:
                self.link[1].append(data)

    def text(self):
        return ' '.join(''.join(self.parts).split())


def article(raw):
    raw = sale_copy_allowance(raw)
    match = re.search(r'<article\b[^>]*>.*?</article>', raw, re.S)
    assert match, 'missing article'
    # A new answer cannot become evidence for itself or for another answer.
    # 2026-11-19: Matthew requested the author name Matt Kerr become Matthew Kerr.
    return Visible(ANSWER.sub('', match.group())).text().replace('Matt Kerr', 'Matthew Kerr')



def without_download_frame(preceding):
    """The download page opens with its two buttons and the price box, set beside the heading (27 December 2026).

    Only that frame is left out: no heading in it, and no paragraph but its own few lines.
    """
    frame = re.search(r'<div class="free-dl" data-kc-cta>.*?<div id="buy" data-kc-cta>.*?<div class="wrap">',
                      preceding, re.S)
    if not frame:
        return preceding
    assert not re.search(r'<h[1-6]\b', frame[0]), 'heading in the download frame'
    lines = [(attrs, Visible(body).text()) for attrs, body in re.findall(r'<p\b([^>]*)>(.*?)</p>', frame[0], re.S)]
    classes = [re.search(r'class="([^"]*)"', attrs) for attrs, _ in lines]
    assert [found[1] if found else '' for found in classes] == [
        'free-dl-line', '', 'price-req', 'price-req', 'hero-note price-anchor', 'hero-note'], \
        'unexpected paragraph in the download frame'
    assert lines[1][1].startswith('Pro shows how to fix every problem'), 'unexpected paragraph in the download frame'
    return preceding.replace(frame[0], '')


def check_answer(raw, spec, site, published):
    _generator, label, facts = spec
    matches = list(ANSWER.finditer(raw))
    assert len(matches) == 1, 'expected one measured answer'
    match = matches[0]
    h1 = re.search(r'<h1\b[^>]*>.*?</h1>', raw, re.S)
    h2 = re.search(r'<h2\b', raw)
    assert h1 and h2 and h1.end() < match.start() < match.end() < h2.start(), \
        'answer must follow h1 and precede first h2'
    # It is the first body paragraph after the byline, ahead of the old lede.
    preceding = raw[h1.end():match.start()]
    preceding = re.sub(r'<p class="byline">.*?</p>', '', preceding, flags=re.S)
    if _generator == 'scripts/articles/pages.py':
        preceding = without_download_frame(preceding)
    assert not Visible(preceding).text(), 'answer must come before other body prose'
    answer = Visible(match.group(1))
    text = answer.text()
    assert 2 <= len(re.split(r'(?<=[.!?])\s+', text)) <= 4, 'use two to four sentences'
    assert not re.search(r'[\u2013\u2014()]', text), 'use plain punctuation'
    assert len(answer.links) == 1, 'missing visible source link'
    attrs, words = answer.links[0]
    assert attrs == {'href': SOURCE} and ''.join(words).strip() == label, \
        'missing visible source link'
    url = urlsplit(attrs['href'])
    assert not any((url.scheme, url.netloc, url.query, url.fragment)), 'use a local clean link'
    target = (site / url.path.lstrip('/') / 'index.html').resolve()
    assert target.is_relative_to(site.resolve()) and target.is_file(), 'missing source page'
    source_texts = (article(target.read_text(encoding='utf-8')), article(published))
    figures = NUMBER.findall(text)
    assert figures, 'answer must contain a number'
    for source in source_texts:
        sourced = set(NUMBER.findall(source))
        for figure in figures:
            assert figure in sourced, f'unsourced number: {figure}'
        for fact in facts:
            assert fact in text and fact in source, f'missing measured context: {fact}'
    return match


def rejected(raw, spec, site, published, reason):
    try:
        check_answer(raw, spec, site, published)
    except AssertionError as error:
        assert reason in str(error), f'control failed for the wrong reason: {error}'
        print(f'CONTROL rejected: {error}', flush=True)
    else:
        raise AssertionError(f'control passed unexpectedly: {reason}')


def check_pages(site, pages=PAGES):
    from test_real_questions_1120 import article_html, check_article_date

    evidence = (site / SOURCE.strip('/') / 'index.html').read_text()
    run = json.loads((site.parent / 'data/free-run.json').read_text())
    current_facts = (f"{run['pages']} pages", f"{run['problems']} problems")
    for name, spec in pages.items():
        raw = (site / name).read_text()
        check_article_date(raw, '2026-11-16')
        if name in {'vs/ahrefs-site-audit-alternative/index.html', 'best/free-seo-audit-tools/index.html'}:
            from test_first_screens_1120 import check_answer as check_first_screen, PAGES as first_screens
            match = check_first_screen(raw, first_screens[name])
            if name.startswith('best/'):
                assert all(fact in Visible(match[1]).text() and fact in article(evidence) for fact in current_facts)
            continue
        if name == 'best/screaming-frog-alternatives/index.html':
            from test_windows_crawl_pages import check_alternatives
            check_alternatives(raw)
            continue
        source = spec[0]
        facts = ((current_facts[0], f"{run['seconds']} seconds")
                 if name in {'mac-seo-audit-tool/index.html', 'download/index.html'} else current_facts)
        spec = source, spec[1], facts
        match = check_answer(raw, spec, site, evidence)
        rejected(raw.replace(match[0], '', 1), spec, site, evidence, 'expected one measured answer')
        figure = NUMBER.search(Visible(match[1]).text())[0]
        invented = match[0].replace(figure, '987654.321', 1)
        rejected(raw.replace(match[0], invented, 1), spec, site, evidence, 'unsourced number: 987654.321')
        missing = re.sub(r'<a href="[^"]+">|</a>', '', match[0])
        assert missing != match[0], 'missing-link plant did not land'
        rejected(raw.replace(match[0], missing, 1), spec, site, evidence, 'missing visible source link')
        late = raw.replace(match[0], '', 1).replace('</article>', match[0] + '</article>', 1)
        rejected(late, spec, site, evidence, 'answer must follow h1 and precede first h2')


def main():
    from test_real_questions_1120 import check_current_inventory

    site = ROOT / 'site'
    check_current_inventory(site, {p.relative_to(site).as_posix(): p.read_text() for p in site.rglob('*.html')})
    check_pages(site)
    print('MEASURED ANSWERS ok: current sources, page structure, dates and negative controls')


if __name__ == '__main__':
    main()
