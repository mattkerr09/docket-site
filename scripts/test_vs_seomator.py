#!/usr/bin/env python3
"""Check the current SEOmator comparison against the saved vendor evidence."""
from __future__ import annotations

import ast
from decimal import Decimal
from html import unescape
from pathlib import Path
import re
import sys
import tempfile

import app_path
import render
from test_measured_answers import Visible
from test_real_questions_1120 import (
    article_html, check_article_date, check_current_inventory, prose, schemas,
    shingles, similarity, without_price_helpers,
)
from test_thank_you_review_ask import environment, protected_state, run, scratch_copy
sys.path.insert(0, str(Path(__file__).resolve().parent / 'articles'))
from comparisons import CHECKED_HUMAN, CHECKED_ISO

ROOT = Path(__file__).resolve().parent.parent
PAGE = 'vs/seomator-alternative/index.html'
# 24 November 2026: build.py automatically gives every /vs/ article a flat
# redirect. This is the only additional HTML output, and is checked below.
REDIRECT = 'vs-seomator-alternative/index.html'
FACTS = Path('/Users/matthewkerr/ops/research/articles/data-2026-11-24/seomator-read/FACTS.md')
# The day the SEOmator pages were last read, as the comparison records it.
READ = 'read ' + CHECKED_HUMAN['seomator']
SECTION_READ = re.compile(r'\bread (\d{1,2} [A-Z][a-z]+ 20\d\d)')
OWNERSHIP = ('We make Check Engine, one of the tools described here. We describe SEOmator from its own '
             f'pages, read on {CHECKED_HUMAN["seomator"]}, and we earn money when you buy Check Engine.')
SOURCES = {
    'https://seomator.com/', 'https://seomator.com/pricing',
    'https://seomator.com/free-seo-audit-tool',
    'https://seomator.com/blog/seomator-open-source-seo-audit-skill-cli',
    'https://github.com/seo-skills/seo-audit-skill',
}
VERIFIED_PAGES = {'seomator': PAGE}
MONEY = re.compile(r'\$[\d,]+(?:\.\d+)?')
BANNED = re.compile(r'\b(?:independent|unbiased|neutral|honest|best|top|our pick|winner)\b|#1', re.I)


def text(raw):
    return Visible(raw).text()


def sourced(section):
    assert len(SECTION_READ.findall(section)) == 1, 'one read date per SEOmator section'
    assert any(f'href="{url}"' in section for url in SOURCES), 'missing primary source'
    assert 'SEOmator' in section, 'dated section must name SEOmator'


def check_page(raw, facts):
    article = article_html(raw)
    title = unescape(re.search(r'<title>(.*?)</title>', raw, re.S).group(1))
    h1 = text(re.search(r'<h1\b[^>]*>.*?</h1>', article, re.S).group())
    assert title == h1 == 'Check Engine SEO vs SEOmator: price, limits, uses'
    assert len(title) <= 60
    # Price helpers are shared copy. Authored product prose and all headings
    # must avoid ranking words, including FAQ and VERIFIED evidence text.
    authored = re.sub(r'<section id="check-engine-price">.*?</section>', '', article, flags=re.S)
    authored = without_price_helpers(authored)
    assert not BANNED.search(text(authored)), 'banned ranking word'
    assert not re.search(r'[\u2013\u2014]', unescape(raw)), 'em or en dash'
    assert not re.search(r'\b(?:free forever|no limits|unlimited|SaaSHub)\b', text(article), re.I)
    assert not re.search(r'\b\d{4}-\d{2}-\d{2}\b', text(article)), 'ISO date in visible copy'
    ownership = f'<p class="ownership">{OWNERSHIP}</p>'
    answer = re.search(r'<p id="measured-answer">(.*?)</p>', article, re.S)
    assert answer and article.index(ownership) < answer.start() < article.index('<h2')
    sentences = re.split(r'(?<=[.!?])\s+', text(answer.group(1)))
    assert 2 <= len(sentences) <= 4
    assert all(phrase in text(answer.group()) for phrase in
               ('monthly cloud platform', '$49.00 a month', 'free, open-source audit engine',
                'one payment instead of a subscription'))
    # Each body section has one local note; each FAQ answer is its own unit.
    body = authored.split('<section class="faq"')[0]
    sections = re.split(r'<h2\b[^>]*>.*?</h2>', body, flags=re.S)
    assert len(sections) == 8, 'expected first screen and seven body sections'
    for section in sections:
        sourced(section)
    method = text(sections[1])
    for phrase in ('costs for a year', 'what is free', 'where it runs', 'how many pages',
                   'output', 'own pages and repository', 'not a test score'):
        assert phrase in method, 'comparison method: ' + phrase
    faq = schemas(raw, 'FAQPage')[0]['mainEntity']
    assert 3 <= len(faq) <= 5
    for item in faq:
        assert 'best' not in item['name'].lower()
        sourced(unescape(item['acceptedAnswer']['text']))
    dates = schemas(raw, 'Article')[0]
    assert dates['datePublished'] == '2026-11-24'
    check_article_date(raw, dates['datePublished'])
    assert f'Updated <time datetime="{CHECKED_ISO["seomator"]}">' in raw, 'updated byline'
    ahead = re.search(r'<h2>Where SEOmator is ahead</h2>(.*?)<h2>', body, re.S).group(1)
    assert 'Check Engine does not do AI-prompt tracking, Google rank tracking or CMS publishing.' in text(ahead)
    # The app reads a Search Console export since 1.3.170. It does not connect to an account.
    assert "from an export file you choose, where SEOmator's account connects to Search Console itself" in text(ahead)
    for phrase in ('MIT', '398 rules', f'{render.N_CHECKS} checks', 'more rules', 'score gates', 'MCP server',
                   'Claude Code skill', 'Core Web Vitals', 'ChatGPT, Gemini and Google AI Mode',
                   'GitHub Action', 'CLI', 'MCP connector for Claude and ChatGPT'):
        assert phrase in text(ahead), 'missing concession or shared feature: ' + phrase
    table = re.search(r'<table class="cmp">(.*?)</table>', authored, re.S).group(1)
    rows = [re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>', row, re.S)
            for row in re.findall(r'<tr>(.*?)</tr>', table, re.S)]
    assert [text(cell) for cell in rows[0]] == [
        'Tool and plan', 'Price for a year', 'Where it runs', 'What it reads', 'What you get']
    assert [text(row[0]) for row in rows[1:]] == [
        'SEOmator Free web audit', 'SEOmator open-source engine', 'SEOmator Starter',
        'SEOmator Growth', 'SEOmator Scale', 'Check Engine']
    ours = rows[-1]
    assert ours[1] == 'One payment: <a href="#check-engine-price">see the price box</a>'
    assert not MONEY.search(ours[1]) and text(ours[3]) == 'Every page of the site; no page cap'
    assert '<section id="check-engine-price">' in article and 'class="price-line"' in article
    amounts = {Decimal(value[1:].replace(',', '')) for value in MONEY.findall(facts)}
    prices = MONEY.findall(text(authored))
    assert set(prices) == {'$49.00', '$99.00', '$249.00', '$490.00', '$990.00', '$2,490.00'}
    assert all(Decimal(value[1:].replace(',', '')) in amounts for value in prices), 'price absent from FACTS.md'
    monthly = re.findall(r'(\$[\d,.]+) a month', text(authored))
    assert set(monthly) == {'$49.00', '$99.00', '$249.00'}
    assert all(re.fullmatch(r'\$[\d,]+\.\d{2}', value) for value in monthly), 'monthly cents missing'
    assert SOURCES <= set(re.findall(r'href="(https?://[^"]+)"', authored))
    # Last, so every other rule is still checked: one page, one reading day.
    other = sorted({'read ' + day for day in SECTION_READ.findall(text(authored))} - {READ})
    assert not other, f'the page gives {other} beside {READ!r}'
    return title, h1, text(answer.group(1)), rows


def main():
    before = protected_state()
    facts = FACTS.read_text()
    with tempfile.TemporaryDirectory(prefix='test-vs-seomator-') as temporary:
        destination = Path(temporary)
        scratch_copy(destination)
        # Require the build to write both routes from the current source.
        for name in (PAGE, REDIRECT):
            (destination / 'site' / name).unlink(missing_ok=True)
        env = environment(destination)
        env['DOCKET_APP'] = str(app_path.find())
        git_dir = run(ROOT, ['git', 'rev-parse', '--absolute-git-dir'], env, quiet=True).strip()
        (destination / '.git').write_text(f'gitdir: {git_dir}\n')
        run(destination, [sys.executable, '-B', 'scripts/build.py'], env)
        site = destination / 'site'
        new = {p.relative_to(site).as_posix(): p.read_text() for p in site.rglob('*.html')}
        check_current_inventory(site, new)
        hub = new['vs/index.html']
        matches = re.findall(r'<h2[^>]*><a href="/vs/seomator-alternative/">.*?</h2><p>.*?</p>', hub, re.S)
        assert len(matches) == 1 and '>Check Engine SEO vs SEOmator</a>' in matches[0]
        redirect = new[REDIRECT]
        assert '<meta name="robots" content="noindex,follow">' in redirect
        assert '<meta http-equiv="refresh" content="0; url=/vs/seomator-alternative/">' in redirect
        raw = new[PAGE]
        title, h1, answer, rows = check_page(raw, facts)
        for name, other in new.items():
            if name != PAGE:
                assert raw != other, 'byte-identical page: ' + name
                for question in schemas(other, 'FAQPage'):
                    assert not ({q['name'] for q in question['mainEntity']}
                                & {q['name'] for q in schemas(raw, 'FAQPage')[0]['mainEntity']}), 'FAQ reused: ' + name
        ours = shingles(prose(raw))
        pair = max((similarity(ours, shingles(prose(other))), name)
                   for name, other in new.items() if name != PAGE)
        assert pair[0] < 0.5, 'Jaccard similarity: ' + str(pair)
        # Extend VERIFIED_PAGES locally: the shared gate is outside allowed_paths.
        source = (destination / 'scripts/articles/comparisons.py').read_text()
        tree = ast.parse(source)
        verified = next(ast.literal_eval(node.value) for node in tree.body
                        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
                        and node.target.id == 'VERIFIED')
        note = re.search(r'<p class="verified-note">.*?</p>', raw, re.S).group()
        assert f"Checked {CHECKED_HUMAN['seomator']}." in text(note)
        for _, url in verified['seomator']:
            assert f'href="{url}"' in note, 'VERIFIED source missing'
        assert VERIFIED_PAGES['seomator'] == PAGE
        print('Title:', title)
        print('H1:', h1)
        print('Word count:', len(prose(raw).split()))
        print('First screen:', answer)
        for row in rows[1:]:
            print('Table row:', ' | '.join(map(text, row)))
        print(f'Max Jaccard: {pair[0]:.6f} with {pair[1]}')
        assert verified['seomator'], 'missing recorded claims'
    assert protected_state() == before, 'source site, workers or data changed'
    print('SEOMATOR ok: copy, sources, dates, prices, concessions and current site inventory')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
