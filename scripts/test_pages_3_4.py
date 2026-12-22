#!/usr/bin/env python3
"""The SEOptimer and SE Ranking pages answer first, keep the dated rival facts and claim no test of a rival."""
from html import unescape
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / 'articles')]

import comparisons
from render import SITE
from windows_test import CE, CE_SECONDS, DAY, SITE_TESTED

SEOPT = 'vs/seoptimer-alternative/index.html'
SERANK = 'vs/se-ranking-vs-screaming-frog/index.html'
OWNER = 'We make Check Engine and earn money when you buy it.'


def words(html):
    return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', html)).split())


def check_shape(raw):
    order = [raw.index(mark) for mark in ('id="measured-answer"', 'class="ownership"', 'id="one-time-price"',
                                          'class="callout compact answer-box"', '<h2')]
    assert order == sorted(order), 'answer placement'
    assert OWNER in words(raw), 'ownership note'
    article = re.search(r'<article\b.*?</article>', raw, re.S)[0]
    text = words(article)
    assert not re.search('[\u2013\u2014]', words(article.split('<table', 1)[0])), 'dash before the first table'
    assert not re.search(r'\b(the reading|the page read|supplied)\b', text, re.I), 'internal note'


def check_run(raw):
    run = words(re.search(r'<p data-run-summary="true">(.*?)</p>', raw, re.S)[1])
    for fact in (DAY, SITE_TESTED, 'a site we own', CE['version'], f'{CE_SECONDS} seconds', f"{CE['score']} out of 100"):
        assert fact in run, f'run summary: {fact}'
    assert 'src="/assets/home-result-fix.webp"' in raw, 'result picture'


def check_seoptimer(raw):
    check_shape(raw)
    check_run(raw)
    text = words(raw)
    assert '<title>SEOptimer alternative with no monthly bill (Mac, Windows)</title>' in raw, 'title'
    for name, monthly, crawls, _ in comparisons._SEOPT_PLANS:
        assert f'SEOptimer {name} ${monthly} a month {crawls} a month' in text, f'{name}: plan'
    assert f"on {comparisons.CHECKED_HUMAN['seoptimer']}" in text, 'read date'
    assert 'Who should stay with SEOptimer' in text, 'who should stay'
    assert 'We have not run SEOptimer' in text, 'no rival test'
    assert 'data-ev-button="vs-seoptimer-top"' in raw and 'data-ev-button="vs-page"' in raw, 'buttons'


def check_seranking(raw):
    check_shape(raw)
    check_run(raw)
    text = words(raw)
    assert '<title>SE Ranking or Screaming Frog: which do I need?</title>' in raw, 'title'
    verdict = words(re.search(r'<p id="measured-answer">(.*?)</p>', raw, re.S)[1])
    for fact in ('Pick SE Ranking', 'Pick Screaming Frog', 'Pay neither yet', '$129', '$279', '500 URLs'):
        assert fact in verdict, f'verdict: {fact}'
    assert f"Checked {comparisons.CHECKED_HUMAN['se-ranking-vs-screaming-frog']}." in text, 'read date'
    assert 'We have not run SE Ranking or Screaming Frog' in text, 'no rival test'
    table = re.search(r'<table class="cmp">(.*?)</table>', raw, re.S)[1]
    assert 'Check Engine' not in table, 'our app in the rival table'
    assert 'data-ev-button="vs-sr-sf"' in raw and 'data-ev-button="vs-page"' in raw, 'buttons'


class Pages(unittest.TestCase):
    def setUp(self):
        self.opt, self.se = ((SITE / name).read_text(encoding='utf-8') for name in (SEOPT, SERANK))

    def test_pages_match_their_facts(self):
        check_seoptimer(self.opt)
        check_seranking(self.se)

    def test_broken_copies_are_refused(self):
        controls = (
            (check_seoptimer, self.opt, '$29 a month', '$19 a month', 'Starter: plan'),
            (check_seoptimer, self.opt, 'We have not run SEOptimer', 'We ran SEOptimer', 'no rival test'),
            (check_seoptimer, self.opt, 'a site we own', 'a site', 'run summary'),
            (check_seranking, self.se, 'Pay neither yet', 'Pay later', 'verdict'),
            (check_seranking, self.se, 'class="ownership"', 'class="note"', 'substring not found'),
        )
        for check, raw, old, new, reason in controls:
            with self.subTest(reason):
                self.assertIn(old, raw)
                with self.assertRaisesRegex((AssertionError, ValueError), reason):
                    check(raw.replace(old, new))


if __name__ == '__main__':
    unittest.main()
