#!/usr/bin/env python3
"""Offline checks for the four long comparisons, supplied facts and protected output."""
from __future__ import annotations

import json
from html import unescape
from pathlib import Path
import re
import sys
import tempfile

from bs4 import BeautifulSoup

import app_path
from test_measured_answers import FAQ_ROW, ANSWER, NUMBER, Visible
from test_real_questions_1120 import check_article_date, check_current_inventory, article_html, prose, schemas, shingles, similarity, without_price_helpers
from test_thank_you_review_ask import environment, protected_state, run, scratch_copy

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / 'scripts/articles'))
from best_compared_sources import PLUGINS, WHITE_LABEL, READ as CURRENT_READ, READ_ISO, READ_WL, READ_WL_ISO
from best_free import READ as FREE_READ, READ_SPIDER

READ = '20 November 2026'
FREE_RUN = json.loads((ROOT / 'data/free-run.json').read_text())
SAMPLE_RUN = json.loads((ROOT / 'data/sample-run.json').read_text())
OWNERSHIP = ('We make Check Engine, one of the tools listed here. We describe every tool '
             'from its own pages, read on 20 November 2026, and we earn money when you buy Check Engine.')
BANNED = re.compile(r'\b(?:independent|unbiased|neutral|honest|best|top|our pick|winner)\b|#1', re.I)
PAGES = {
    'best/index.html': ('SEO tools compared, by the job you are doing', {'500'},
                        ('https://www.screamingfrog.co.uk/seo-spider/',)),
    'best/free-seo-audit-plugins-wordpress/index.html': ('WordPress SEO audit plugins compared', {'1'},
                        ('https://plugin.squirrly.co/wordpress-seo-pricing/',)),
    'best/free-seo-audit-tools/index.html': ('Free SEO audit: tools and limits', {str(FREE_RUN['pages']), str(FREE_RUN['problems']), '500', '5,000', '1', '10'},
                        ('/vs/screaming-frog-alternative/', 'https://www.screamingfrog.co.uk/seo-spider/',
                         'https://ahrefs.com/webmaster-tools', 'https://www.semrush.com/prices/')),
    'best/white-label-seo-audit-tools/index.html': ('White-label SEO audit tools compared', {'599.00'},
                        ('https://www.link-assistant.com/pricing.html',)),
}
LISTS = {
    'best/free-seo-audit-plugins-wordpress/index.html': PLUGINS,
    'best/white-label-seo-audit-tools/index.html': WHITE_LABEL,
}
MONEY = re.compile(r'[$£€]\d[\d,]*(?:\.\d+)?')


# The hub and the free-tools page were read again on 21 December 2026, all but Screaming Frog's own pages.
FREE_PAGES = {'best/index.html', 'best/free-seo-audit-tools/index.html'}


def source_read(name):
    if name == 'best/white-label-seo-audit-tools/index.html':
        return READ_WL
    return FREE_READ if name in FREE_PAGES else CURRENT_READ


def source_date(name, source):
    """The day one linked source was read."""
    return READ_SPIDER if name in FREE_PAGES and 'screamingfrog' in source else source_read(name)


def ownership(name):
    read = source_read(name)
    if name in FREE_PAGES:
        read = f'{read} (Screaming Frog on {READ_SPIDER})'
    return OWNERSHIP.replace(READ, read)


def check_page(name, raw):
    title, figures, sources = PAGES[name]
    read = source_read(name)
    actual = unescape(re.search(r'<title>(.*?)</title>', raw, re.S)[1])
    assert actual == title and len(actual) <= 60, 'title or title length'
    body = article_html(raw)
    text = prose(raw)
    assert not BANNED.search(text.replace('Best desktop SEO crawler for Windows, compared', '')
                             .replace('best desktop SEO crawler for Windows, compared', '')
                             .replace('the top problem in full', 'the first problem in full')
                             .replace('The best SEO audit tools for Mac, compared', '')), 'ranking word in article'
    assert not BANNED.search(actual), 'ranking word in title'
    assert not re.search(r'[\u2013\u2014]', Visible(without_price_helpers(body)).text()), 'plain punctuation required'
    assert not re.search(r'\b\d{4}-\d{2}-\d{2}\b|\b(?:(?i:codex)|manifest|Article Studio)\b|\b\S+\.(?:json|py)\b', text), 'internal copy'
    answers = list(ANSWER.finditer(raw))
    assert len(answers) == 1, 'expected one answer'
    answer = answers[0]
    h1 = re.search(r'<h1\b[^>]*>.*?</h1>', raw, re.S)
    h2 = re.search(r'<h2\b', raw)
    assert h1 and h2 and h1.end() < answer.start() < answer.end() < h2.start(), 'answer placement'
    before = re.sub(r'<p class="byline">.*?</p>', '', raw[h1.end():answer.start()], flags=re.S)
    lead = BeautifulSoup(before, 'html.parser')
    for cta in lead.select('#try'):
        assert cta.select_one('a[href^="/buy/?src=hub-best"]'), 'missing hub checkout'
        cta.decompose()
    # Our own line with the live price may open the page; who we are follows it at once, before anything about a rival.
    price = lead.find('p')
    if price is not None and price.get('id') == 'one-time-price':
        assert price.find_next_sibling('p')['class'] == ['ownership'], 'ownership before answer'
        price.decompose()
    assert ' '.join(lead.get_text().split()) == ownership(name), 'ownership before answer'
    first = Visible(answer[1]).text()
    assert 2 <= len(re.split(r'(?<=[.!?])\s+', first)) <= 4, 'answer sentence count'
    assert set(NUMBER.findall(first)) == figures, 'unsourced answer figure'
    if 'plugins-wordpress' in name:
        assert '1 audit suite page a month' in first, 'missing sourced plugin allowance'
    for url in sources:
        assert f'href="{url}"' in answer[0], 'answer source missing'
    method = re.search(r'<h2>How this comparison works</h2>(.*?)(?=<h2>)', raw, re.S)
    assert method, 'method missing'
    for wording in ('price for a year', 'free version and its limit', 'desktop, cloud or a plugin',
                    'vendor\'s own pages', read, 'free first', 'lowest price for a year',
                    'ties alphabetical', 'comparison of stated facts, not a test score'):
        assert wording in Visible(method[1]).text(), 'method criterion missing: ' + wording
    check_article_date(raw, READ_WL_ISO if name == 'best/white-label-seo-audit-tools/index.html' else READ_ISO if name in LISTS else '2026-12-21')
    editorial = Visible(without_price_helpers(body)).text()
    assert not re.search(r'percent off|November price', editorial, re.I), 'sale comparison wording'
    from test_first_screens_1120 import check_monthly_cents

    check_monthly_cents(editorial)
    notes = re.findall(r'<p class="verified-note">.*?</p>', body, re.S)
    assert any(f'own pages on {source_date(name, source)}' in note for note in notes
               for source in sources if source.startswith('https://') and source in note), 'rival section date missing'
    for source in sources:
        if source.startswith('https://'):
            assert any(source in note and source_date(name, source) in note for note in notes), 'rival section date or source missing'
    sections = dict(re.findall(r'<section data-rival="([^"]+)">(.*?)</section>', body, re.S))
    rows = re.findall(r'<tr data-tool="([^"]+)">(.*?)</tr>', body, re.S)
    if name in LISTS:
        tools = sorted(LISTS[name], key=lambda t: (not t.has_free, t.annual is None, t.annual or 0, t.name.casefold()))
        assert len(rows) >= 10, 'fewer than ten tools'
        assert [unescape(tool) for tool, _ in rows] == [tool.name for tool in tools], 'tool order or inventory'
        assert set(map(unescape, sections)) == {tool.name for tool in tools} | (
            {'Ahrefs SEO plugin'} if 'plugins-wordpress' in name else set()), 'rival sections missing'
        for (label, row), tool in zip(rows, tools):
            values = [Visible(v).text() for v in re.findall(r'<td>(.*?)</td>', row, re.S)]
            assert len(values) == 5 and 'Check Engine' not in label
            assert values[:3] == [tool.kind, tool.free, tool.feature], label
            year = 'Year cost not confirmed.' if tool.annual is None else f'Year comparison: ${tool.annual:,.2f}.'
            assert values[3] == f'{tool.price} {year}', 'price not in supplied facts: ' + label
            detail = sections[label]
            assert tool.detail in Visible(detail).text(), label
            assert detail.count('<p class="verified-note">') == 1, label
            for _, source in tool.sources:
                assert all(f'href="{source}"' in fragment and read in fragment
                           and 'rel="nofollow noopener"' in fragment for fragment in (row, detail)), 'rival section date or source missing'
    if 'white-label' in name:
        from render import _human_date
        assert not lead.find('p'), 'answer must be the first paragraph after the byline'
        assert first.startswith('We found no ongoing free plan') and 'branded audit report' in first
        assert f'href="{SAMPLE_RUN["branded_image"]["src"]}"' in body
        assert f'This report is dated {_human_date(SAMPLE_RUN["report_date"])}.' in text
        assert f'It was recorded on {_human_date(SAMPLE_RUN["recorded"])}.' in text
        assert f"{SAMPLE_RUN['pages']} pages" in text and f"{SAMPLE_RUN['issues']} issues" in text
        assert 'after launch' in text and 'planned feature' in text
        assert 'logo upload not confirmed' in text
    faq = schemas(raw, 'FAQPage')
    assert len(faq) == 1 and 3 <= len(faq[0]['mainEntity']) <= 5, 'FAQ count'
    visible = FAQ_ROW.findall(raw)
    assert [(Visible(q).text(), Visible(a).text()) for q, a in visible] == [
        (Visible(q['name']).text(), Visible(q['acceptedAnswer']['text']).text()) for q in faq[0]['mainEntity']], 'FAQ schema differs'
    bodies = re.findall(r'<tbody>(.*?)</tbody>', body, re.S)
    return first, len(rows) if rows else sum(len(re.findall(r'<tr\b', b)) for b in bodies)


def rejected(name, raw, reason):
    try:
        check_page(name, raw)
    except AssertionError as error:
        assert reason in str(error), f'wrong rejection: {error}'
        print('CONTROL rejected: ' + str(error), flush=True)
    else:
        raise AssertionError('control accepted: ' + reason)


def main():
    before = protected_state()
    with tempfile.TemporaryDirectory(prefix='test-best-compared-3-') as temporary:
        destination = Path(temporary)
        scratch_copy(destination)
        env = environment(destination)
        env['DOCKET_APP'] = str(app_path.find())
        git_dir = run(ROOT, ['git', 'rev-parse', '--absolute-git-dir'], env, quiet=True).strip()
        (destination / '.git').write_text(f'gitdir: {git_dir}\n')
        bundle = (destination / 'data/bundle.json').read_bytes()
        run(destination, [sys.executable, '-B', 'scripts/build.py'], env)
        site = destination / 'site'
        new = {p.relative_to(site).as_posix(): p.read_text() for p in site.rglob('*.html')}
        check_current_inventory(site, new)
        assert (destination / 'data/bundle.json').read_bytes() == bundle
        for name in PAGES.keys() - {'best/index.html'}:
            assert f'href="/{name.removesuffix("index.html")}"' in new['best/index.html']
        all_shingles = {name: shingles(prose(raw)) for name, raw in new.items()}
        questions = {}
        for name, raw in new.items():
            for faq in schemas(raw, 'FAQPage'):
                for q in faq['mainEntity']:
                    questions.setdefault(q['name'].casefold(), []).append(name)
        for name in PAGES:
            raw = new[name]
            first, rows = check_page(name, raw)
            pairs = sorted(((similarity(all_shingles[name], value), other) for other, value in all_shingles.items() if other != name), reverse=True)
            assert pairs[0][0] < .5, 'site Jaccard too high'
            assert all(similarity(all_shingles[name], all_shingles[other]) < .40 for other in PAGES if other != name), 'batch Jaccard too high'
            for q in schemas(raw, 'FAQPage')[0]['mainEntity']:
                assert questions[q['name'].casefold()] == [name], 'FAQ reused on site'
            print(f'PAGE /{name.removesuffix("index.html")} | {PAGES[name][0]} | rows {rows} | {len(prose(raw).split())} words | max Jaccard {pairs[0][0]:.4f} with /{pairs[0][1].removesuffix("index.html")}', flush=True)
            print('ANSWER ' + first, flush=True)
            rejected(name, raw.replace(ownership(name), 'We make a tool.', 1), 'ownership before answer')
            rejected(name, raw.replace('How this comparison works', 'About the list', 1), 'method missing')
            rejected(name, raw.replace('<h1', '<h1', 1).replace('</h1>', ' winner</h1>', 1), 'ranking word')
            mutated = re.sub(r'(<p class="verified-note">.*?</p>)',
                             lambda m: m[0].replace(source_read(name), '19 November 2026')
                             .replace(READ_SPIDER, '19 November 2026'), raw, flags=re.S)
            rejected(name, mutated, 'rival section date')
            match = ANSWER.search(raw)
            number = NUMBER.search(Visible(match[1]).text())[0]
            invented = match[0].replace(number, '987654.321', 1)
            rejected(name, raw.replace(match[0], invented, 1), 'unsourced answer figure')
            missing_source = match[0].replace(f'href="{PAGES[name][2][0]}"', 'href="https://example.invalid/"', 1)
            rejected(name, raw.replace(match[0], missing_source, 1), 'answer source missing')
            if name in LISTS:
                rows = list(re.finditer(r'<tr data-tool="[^"]+">.*?</tr>', raw, re.S))
                rejected(name, raw.replace(rows[0][0], '', 1),
                         'fewer than ten tools' if len(rows) == 10 else 'tool order or inventory')
                priced = next(row for row in rows if MONEY.search(row[0].split('Year comparison:')[0]))
                value = MONEY.search(priced[0])[0]
                rejected(name, raw.replace(priced[0], priced[0].replace(value, '$987654.32', 1), 1), 'price not in supplied facts')
                monthly = re.search(r'\$\d[\d,]*\.\d{2} a month', raw)
                assert monthly, 'monthly control missing'
                rejected(name, raw.replace(monthly[0], re.sub(r'\.\d{2}', '', monthly[0]), 1), 'monthly cents missing')

        import comparisons
        assert sum(map(len, comparisons.VERIFIED.values())) >= 162, 'sourced claims dropped'
        for key, name in {'wl-tools': 'best/white-label-seo-audit-tools/index.html',
                          'wordpress-compared': 'best/free-seo-audit-plugins-wordpress/index.html'}.items():
            assert comparisons.CHECKED_ISO[key] == (READ_WL_ISO if key == 'wl-tools' else READ_ISO)
            claims = comparisons.VERIFIED[key]
            for claim, source in claims:
                assert claim and f'href="{source}"' in new[name], 'registry source missing'
            assert {tool.name for tool in LISTS[name]} <= {claim.split(':', 1)[0] for claim, _ in claims}
        run(destination, [sys.executable, '-B', 'scripts/verify_competitive_claims.py'], env)
    assert protected_state() == before, 'protected source tree changed'
    print('BEST COMPARED 3 ok: four comparisons, dated facts, ordering, controls, similarity and protected output')


if __name__ == '__main__':
    main()
