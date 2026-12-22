#!/usr/bin/env python3
"""Offline Round 3 regression gate. All builds stay in a disposable copy."""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

import app_path
import test_measured_answers as round_one
import test_measured_answers_2 as round_two
from test_measured_answers import ANSWER, NUMBER, Visible, article as _article
from test_thank_you_review_ask import environment, protected_state, run, scratch_copy


def article(raw):
    """The article text with the author's name as the site writes it today.

    The published base was built when the byline said Matt Kerr; the author is now Matthew Kerr
    (Matthew's order, 19 November). The comparison is about the measurement, not the name.
    """
    return _article(raw).replace("Matt Kerr", "Matthew Kerr")


PAGES = {
    # E5: Sitebulb alternative.
    'vs/sitebulb-alternative/index.html': (
        'scripts/articles/comparisons.py', '/learn/seo-audit/',
        'small-business audit results', ('12 of the 14 sites', 'network checks off'),
    ),
    # E10: how to check my website for technical SEO issues for free.
    'tools/website-checker/index.html': (
        'scripts/articles/tools_website_checker.py', '/tools/seo-checker/',
        'published small-business audits', ('86 pages', '42.5 problems', 'default settings'),
    ),
}


def check_answer(raw, spec, site, published):
    _generator, source, label, facts = spec
    matches = list(ANSWER.finditer(raw))
    assert len(matches) == 1, 'expected one measured answer'
    match = matches[0]
    h1 = re.search(r'<h1\b[^>]*>.*?</h1>', raw, re.S)
    h2 = re.search(r'<h2\b', raw)
    assert h1 and h2 and h1.end() < match.start() < match.end() < h2.start(), \
        'answer must follow h1 and precede first h2'
    preceding = raw[h1.end():match.start()]
    preceding = re.sub(r'<p class="byline">.*?</p>', '', preceding, flags=re.S)
    # What the app is and its live price open the page (21 December); the measured answer is next.
    preceding = re.sub(r'<p id="check-engine-answer">.*?</p>', '', preceding, count=1, flags=re.S)
    assert not Visible(preceding).text(), 'answer must come before other body prose'
    answer = Visible(match.group(1))
    text = answer.text()
    assert 2 <= len(re.split(r'(?<=[.!?])\s+', text)) <= 4, 'use two to four sentences'
    assert not re.search(r'[\u2013\u2014()]', text), 'use plain punctuation'
    assert len(answer.links) == 1, 'missing visible source link'
    attrs, words = answer.links[0]
    assert attrs == {'href': source} and ''.join(words).strip() == label, \
        'missing visible source link'
    url = urlsplit(attrs['href'])
    assert not any((url.scheme, url.netloc, url.query, url.fragment)), 'use a local clean link'
    target = (site / url.path.lstrip('/') / 'index.html').resolve()
    assert target.is_relative_to(site.resolve()) and target.is_file(), 'missing source page'
    # Neither a new answer nor a number added elsewhere in this job can become
    # its own evidence. Require the built and already-published source article.
    source_texts = (article(target.read_text(encoding='utf-8')), article(published))
    figures = NUMBER.findall(text)
    assert figures, 'answer must contain a number'
    assert len(set(figures)) <= 2, 'use one or two measured figures'
    for source_text in source_texts:
        sourced = set(NUMBER.findall(source_text))
        for figure in figures:
            assert figure in sourced, f'unsourced number: {figure}'
        for fact in facts:
            assert fact in text and fact in source_text, f'missing measured context: {fact}'
    return match


def rejected(raw, spec, site, published, reason):
    try:
        check_answer(raw, spec, site, published)
    except AssertionError as error:
        assert reason in str(error), f'control failed for the wrong reason: {error}'
        print(f'CONTROL rejected: {error}', flush=True)
    else:
        raise AssertionError(f'control passed unexpectedly: {reason}')


def check_typed_figures(destination, env):
    # Use today's real figures so sourcing still passes. The number gate must
    # reject the lost derivation in each answer, including either median.
    for generator, expression, literal in (
        ('scripts/articles/comparisons.py', '{n}', '14'),
        ('scripts/articles/tools_website_checker.py', '{fa_pages:g}', '86'),
        ('scripts/articles/tools_website_checker.py', '{fa_problems:g}', '42.5'),
    ):
        path = destination / generator
        original = path.read_text(encoding='utf-8')
        match = ANSWER.search(original)
        assert match and expression in match.group(), 'typed-figure plant did not land'
        changed = match.group().replace(expression, literal, 1)
        try:
            path.write_text(original[:match.start()] + changed + original[match.end():],
                            encoding='utf-8')
            result = subprocess.run([sys.executable, '-B', 'scripts/verify_numbers.py'],
                                    cwd=destination, env=env, capture_output=True, text=True)
            output = result.stdout + result.stderr
            assert result.returncode == 1, f'typed-figure control exit {result.returncode}: {output}'
            assert re.search(rf'{re.escape(path.name)}:\d+\s+{re.escape(repr(literal))}', output), \
                f'typed-figure control failed for the wrong reason: {output}'
            print(f'CONTROL rejected typed {literal} in {path.name}: exit {result.returncode}',
                  flush=True)
        finally:
            path.write_text(original, encoding='utf-8')


def check_changed_dataset(destination, env):
    # Change only the disposable dataset. This also catches a typed "12",
    # which the existing number gate allows for unrelated examples.
    path = destination / 'data/field-audits.json'
    data = json.loads(path.read_text())
    hit = next(a for a in data['audits'] if a['by_area'].get('Crawlability & indexing', 0) > 0)
    data['audits'].append(hit)
    data['sites'] = len(data['audits'])
    data['median']['pages'] += 0.25
    data['median']['problems'] += 0.25
    path.write_text(json.dumps(data), encoding='utf-8')
    print('Building changed-dataset control', flush=True)
    run(destination, [sys.executable, '-B', 'scripts/build.py'], env)
    site = destination / 'site'
    crawl_hit = sum(1 for a in data['audits'] if a['by_area'].get('Crawlability & indexing', 0) > 0)
    crawl = f"problems on {crawl_hit} of the {len(data['audits'])} sites"
    medians = f"{data['median']['pages']:g} pages and {data['median']['problems']:g} problems"
    for answer_page, source_page, figures in (
        ('vs/sitebulb-alternative', 'learn/seo-audit', crawl),
        ('tools/website-checker', 'tools/seo-checker', medians),
    ):
        match = ANSWER.search((site / answer_page / 'index.html').read_text())
        assert match and figures in Visible(match.group(1)).text(), \
            f'{answer_page}: answer figures did not follow the dataset'
        assert figures in article((site / source_page / 'index.html').read_text()), \
            f'{source_page}: source figures did not follow the dataset'
    print('PASS both answers and source pages follow the changed dataset', flush=True)


def check_pages(site):
    from test_real_questions_1120 import check_article_date

    assert PAGES.keys().isdisjoint(round_one.PAGES.keys() | round_two.PAGES.keys())
    data = json.loads((site.parent / 'data/field-audits.json').read_text())
    crawlability = sum(a['by_area'].get('Crawlability & indexing', 0) > 0 for a in data['audits'])
    measured = {
        'vs/sitebulb-alternative/index.html': (f"{crawlability} of the {data['sites']} sites", 'network checks off'),
        'tools/website-checker/index.html': (f"{data['median']['pages']:g} pages", f"{data['median']['problems']:g} problems", 'default settings'),
    }
    for name, (generator, source, label, _) in PAGES.items():
        spec = generator, source, label, measured[name]
        raw = (site / name).read_text()
        evidence = (site / source.strip('/') / 'index.html').read_text()
        match = check_answer(raw, spec, site, evidence)
        check_article_date(raw, '2026-11-16')
        rejected(raw.replace(match[0], '', 1), spec, site, evidence, 'expected one measured answer')
        figure = NUMBER.search(Visible(match[1]).text())[0]
        rejected(raw.replace(match[0], match[0].replace(figure, '987654.321', 1), 1), spec, site,
                 evidence, 'unsourced number: 987654.321')
        missing = match[0].replace(f'<a href="{source}">', '').replace('</a>', '')
        assert missing != match[0], 'missing-link plant did not land'
        rejected(raw.replace(match[0], missing, 1), spec, site, evidence, 'missing visible source link')
        late = raw.replace(match[0], '', 1).replace('</article>', match[0] + '</article>', 1)
        rejected(late, spec, site, evidence, 'answer must follow h1 and precede first h2')


def main():
    before = protected_state()
    with tempfile.TemporaryDirectory(prefix='test-measured-answers-3-') as temporary:
        destination = Path(temporary)
        scratch_copy(destination)
        env = environment(destination)
        env['DOCKET_APP'] = str(app_path.find())
        run(destination, [sys.executable, '-B', 'scripts/build.py'], env)
        site = destination / 'site'
        round_one.check_pages(site)
        round_two.check_pages(site)
        check_pages(site)
        check_typed_figures(destination, env)
        for command in ([sys.executable, '-B', 'scripts/verify_numbers.py'],
                        [sys.executable, '-B', 'scripts/lint.py', 'site'],
                        [sys.executable, '-B', 'scripts/verify_structured_data_matches_page.py'],
                        [sys.executable, '-B', 'scripts/verify_link_graph.py']):
            run(destination, command, env)
        check_changed_dataset(destination, env)
    assert protected_state() == before, 'source site/, workers/ or data/ changed'
    print('MEASURED ANSWERS 3 ok: current measurement sources, dates, earlier pages and negative controls')


if __name__ == '__main__':
    main()
