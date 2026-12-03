#!/usr/bin/env python3
"""hreflang values that are not valid language codes: `intl.hreflang_codes`.

Target query: "hreflang wrong language code". Deliberately NOT the same page as
/how-to/fix-hreflang-return-tags/, which owns reciprocity (a set that is
complete and correctly spelled and still ignored), or
/how-to/fix-lang-attribute-mismatch/, which owns "which of three faults do I
have". This one explains the shape of the value, how the report sorts codes
and what the crawl can see.

Sourced from `intl.hreflang_codes` in
`backend/seo_engine/checks/international.py` at the tree shipped as v1.3.69
(the last change to that file, `4f6467e`, is an ancestor of the release
commit), from `extract.py` where `page.hreflang` is populated, and from the
three tests that record what went wrong:

  * test_hreflang_case_is_not_an_error.py
  * test_a_deprecated_code_is_not_an_unknown_one.py
  * test_a_real_language_is_not_unrecognised.py

The December check facts come from the pinned check row. The original guide
predated the private-use, unsupported-region and unknown-region cases.

Second narrowing, same class: the check keeps a `seen` set across the whole
crawl, so each distinct code string is judged once. The count is distinct
codes, not tags and not pages.

Third: `page.hreflang` is built only from `link rel="alternate"` elements in
crawled HTML. Google documents two other carriers (the HTTP `Link:` header and
XML sitemaps), and neither reaches this check.

Every figure and date is a constant below and interpolated: the registry counts
were recomputed from the registry file itself on the read date, not recalled.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from check_merges import check_row, check_section, finding_wording, sentences  # noqa: E402
from render import render  # noqa: E402

#: The three external sources, read at their canonical homes on READ_ON.
#: Section pointers are constants rather than sentences so a re-reading is one
#: edit and the prose cannot drift away from it.
RFC_URL = "https://www.rfc-editor.org/rfc/rfc5646.html"
RFC = "RFC 5646"
BCP = "BCP 47"
S_CASE = "section 2.1.1"
S_LANG = "section 2.2.1"
S_REGION = "section 2.2.4"
IANA_URL = "https://www.iana.org/assignments/language-subtag-registry"
IANA = "IANA language subtag registry"
GOOGLE_URL = ("https://developers.google.com/search/docs/"
              "specialty/international/localized-versions")
GOOGLE = "Google's localized-versions documentation"
# Re-read 2026-10-19: RFC 5646 (2.1.1, 2.2.1, 2.2.4, 3.1.6), the IANA registry (File-Date now 2026-09-17; the 190, 6 and 184 counts, the six pairings and GB are unchanged) and Google's localized-versions page (updated 2026-09-21). Four sentences corrected below.
READ_ON = "19 October 2026"

#: Standards named in the body. They carry digits, so they live here.
ISO_LANG = "ISO 639-1"
ISO_REGION = "ISO 3166-1 alpha-2"
ISO_SCRIPT = "ISO 15924"
M49 = "UN M.49"

#: Recomputed from the registry file on READ_ON by parsing every `Type:
#: language` record: 190 two-letter subtags, of which 6 carry `Deprecated:`.
#: The `File-Date` header of the copy read is REGISTRY_DATE.
REGISTRY_DATE = "2026-09-17"
N_CURRENT_TWO_LETTER = 184
N_DEPRECATED = 6
#: Docket's own table, reconciled against that set: the 184 current subtags plus
#: `bh`, kept because a site publishing it has an out-of-date tag rather than an
#: unrecognisable one.
N_TABLE = 185
#: `_REGION_TYPOS` — the whole of Docket's region knowledge.
N_REGION_STRINGS = 3


def hreflang_codes() -> Path:
    body = f"""
<p class="lede">An audit came back saying an hreflang value is not a valid language code, or you
are looking at a tag you suspect is wrong and want to know before you edit a template that ships
on every page. The question splits in two, and the useful half is the second: what makes a value
invalid, and how much of that can a crawler actually tell you.</p>

<h2>The shape a value has to take</h2>

<p>An hreflang value is a language subtag, then optionally a script, then optionally a region,
joined by hyphens. Docket's <code>intl.hreflang_codes</code> check matches exactly that and
nothing else:</p>

<pre><code>language   en  de  ceb
script     Hant  Cyrl
region     GB  419</code></pre>

<p>Per <a href="{RFC_URL}#section-2.2.1">{RFC} {S_LANG}</a> (the document {BCP} points at)
two-character language subtags "were defined in the IANA registry according to the assignments
found in the standard" {ISO_LANG}, and three-character ones come from the other parts of that
standard. Per <a href="{RFC_URL}#section-2.2.4">{S_REGION}</a>, two-letter regions come from
{ISO_REGION} and "three-character region subtags consist solely of digit (number) characters"
from the {M49} statistical codes. Scripts are {ISO_SCRIPT}. All read at rfc-editor.org
on {READ_ON}.</p>

<p>Things that fail the shape test and are reported: <code>en_US</code> with an underscore,
which is how locales are written in a lot of codebases and never how an hreflang value is
written; <code>en-GBR</code>, the three-letter country code; anything with a stray space or a
trailing comma from a templating loop.</p>

<h2>How to read the findings</h2>

<p>Read the severity alongside the code. The audit distinguishes syntax errors, old codes
and limits in what its reference tables cover.</p>

<p><strong><code>intl.hreflang_bad_code</code>, at MEDIUM.</strong> The shape is wrong, or the
region is one of {N_REGION_STRINGS} strings Docket holds as known-wrong. Effort is marked
trivial, because it is a find-and-replace in one template.</p>

<p><strong><code>intl.hreflang_deprecated_lang</code>, at LOW.</strong> A well-formed value
naming a real language by a subtag the registry has retired.</p>

<p><strong><code>intl.hreflang_unrecognised_lang</code>, at NOTICE.</strong> A well-formed
value whose language Docket's table does not contain. It carries the tool-limit flag, scores
nothing, and stays off the fix list. It is a statement about Docket, not about your markup.</p>

<h2>What this check does not validate</h2>

<p>Put first, because it is the difference between a clean result and a correct one.</p>

<p><strong>The audit can only check the country list it has.</strong> A code absent from
that list gets a notice. Docket holds {N_REGION_STRINGS} known mistakes: <code>uk</code>, which it rewrites to
<code>GB</code>; <code>eu</code>, which is not a country; and <code>en</code>, which is a
language sitting in the region slot. Private-use regions such as <code>XX</code> and
<code>QQ</code> also count as invalid. The language-in-the-region-slot case is caught
only when that language is English: <code>de-en</code> is reported,
<code>de-fr</code> is not.</p>

<p><strong>Capitalization is not an error, and Docket will not pretend it is.</strong> {RFC}
{S_CASE} is unambiguous: "At all times, language tags and their subtags, including private use
and extensions, are to be treated as case insensitive". The standard recommends uppercase
regions as a convention, and a convention is not a defect. This is in the code because Docket
got it wrong in public. An earlier table mapped <code>us</code> to <code>US</code> and
<code>za</code> to <code>ZA</code>, and because the region is lowercased before the lookup, two
professionally run sites were told <code>en-US</code> was broken and handed
<code>en-US</code> as the correction. One of them serves every one of its tags lowercase and
they work.</p>

<p><strong>Only tags in crawled HTML are seen.</strong> The values come from
<code>link rel="alternate"</code> elements in the pages the crawl fetched. {GOOGLE} describes
two other ways to declare the same thing: an HTTP <code>Link:</code> header, which it
describes as useful for non-HTML files, and annotations in an XML sitemap. Neither reaches this check,
so a site that declares hreflang in its sitemap gets silence here rather than a clean bill.</p>

<p><strong>The count is distinct codes.</strong> Each value string is judged once for the whole
crawl. A template repeating one wrong code on every page produces one entry, not one per page,
and the URL shown beside it is the first page the crawler happened to see it on rather than the
only one to fix.</p>

<h2>The one region typo worth its own paragraph</h2>

<p><code>en-uk</code> is the common one, and it is genuinely wrong rather than
stylistically wrong. In the {IANA} (the list {BCP} defers to, read on {READ_ON} at the URL
below, <code>File-Date</code> {REGISTRY_DATE}) the record reading
<code>Description: United Kingdom</code> has the subtag <code>GB</code>. There is no
region record for <code>UK</code>; the only <code>uk</code> in the registry is the language
Ukrainian. {GOOGLE} states the consequence directly: "Only language
codes listed in {ISO_LANG} and region codes listed in ISO 3166-1 Alpha 2 are supported; other
codes that aren't listed in those standards, such as es-419, aren't supported."</p>

<p>The distinction matters for <code>es-419</code>. {BCP} permits {M49} numerics
in the region slot. The value passes the format test and gets a separate finding
for Google support.</p>

<h2>Retired subtags: a tidy-up, not a fault</h2>

<p>{N_DEPRECATED} two-letter language subtags in the registry carry both a deprecation and a
replacement. The registry's own pairings, read on {READ_ON}:</p>

<pre><code>in -&gt; id   Indonesian      iw -&gt; he   Hebrew
ji -&gt; yi   Yiddish         jw -&gt; jv   Javanese
mo -&gt; ro   Moldavian       bh -&gt; bih  Bihari languages</code></pre>

<p>This finding exists because of a specific piece of dishonesty. A global retailer publishing
<code>in-ID</code> across its hreflang block was told Docket did not recognize the language:
true of Docket's table, and useless, because <code>in</code> is not an unknown language. It is
the superseded subtag for Indonesian and the registry names its replacement. A notice saying
"our fault, nothing to do" was sitting on something with a documented answer.</p>

<p>What the finding deliberately does not say is that search engines ignore the old form.
Nobody outside those companies can measure that, so the claim is absent and the severity is LOW.
The recommendation is the registry's: use the current subtag, and change the matching entries on
the pages at the other end in the same edit, or the pair stops lining up. That pairing rule is
the subject of <a href="/how-to/fix-hreflang-return-tags/">how to fix hreflang return
tags</a>, and it is the more expensive failure of the two.</p>
<p>If the reported problem is with the URL itself, see
<a href="/how-to/hreflang-targets-that-look-dead/">why an hreflang target is reported as dead</a>.</p>

<h2>When Docket says it does not recognize a language</h2>

<p>Docket's language table holds {N_TABLE} two-letter subtags: the {N_CURRENT_TWO_LETTER}
current in the registry as of <code>File-Date</code> {REGISTRY_DATE}, plus <code>bh</code>,
which is deprecated rather than unknown. A value whose language is not in that table is
well-formed, may be entirely correct, and gets a notice that scores zero.</p>

<p>Two real cases explain why it is a notice. Cebuano is <code>ceb</code>. It has no two-letter
form at all, so no two-letter table can ever contain it, and {RFC} {S_LANG} permits the
three-letter subtag. Aragonese is <code>an</code>, an ordinary current subtag that was simply
missing from an earlier, shorter version of the table; a real multilingual site was told its
language was unrecognised, and the fix was to widen the table rather than to soften the wording.
Docket cannot tell your typo from our short list, so it says which of the two it is claiming.</p>

<p>The honest use of that notice: read the codes it lists, and check any you do not recognize
yourself against the <a href="{IANA_URL}">{IANA}</a>. That file is plain text and searchable in
a browser.</p>

<h2>Checking a value without running anything</h2>

<p>Pull the tags off a page and read the values in one column:</p>

<pre><code>curl -s https://example.com/ | grep -o 'hreflang="[^"]*"' | sort -u</code></pre>

<p>Then, for each value you are unsure of, search the registry file for the language subtag and
for the region separately. A record that carries both a <code>Deprecated</code> line and a <code>Preferred-Value</code>
line names its replacement there; a deprecated record with no <code>Preferred-Value</code> has no
replacement mapping. A region you cannot find at all is the <code>en-uk</code> case: Google's
documentation says codes outside those standards are not supported, so do not expect that tag to
connect the page to anything.</p>

<p>If the codes all check out and the set still is not working, the fault is one page over.
Either the cluster is not reciprocal, or the declared language of the page contradicts its own
prose. <a href="/how-to/fix-lang-attribute-mismatch/">hreflang and html lang mismatch</a>
separates those. <a href="/learn/what-docket-checks/">What Docket checks</a> lists the rest of
the indexing area these findings sit in.</p>

<p><a class="btn" href="/download/">Download Docket</a></p>
"""
    row = check_row("intl.hreflang_codes")
    invalid = finding_wording(row, "intl.hreflang_bad_code", "invalid hreflang code")
    retired = finding_wording(row, "intl.hreflang_deprecated_lang", "a superseded language subtag")
    unsupported = finding_wording(row, "intl.hreflang_unsupported_region", "Google does not support")
    unknown = finding_wording(row, "intl.hreflang_unrecognised_region", "this audit does not recognise")
    body += check_section(
        row, "What Docket reads from the crawl",
        " ".join(sentences(row, "condition")[:3]),
        f'Look for "{invalid}" on a malformed value and "{retired}" on an old language code.',
        f'A numeric region can get the low-severity finding for a code "{unsupported}". '
        f'An unfamiliar language or region gets a notice for a code "{unknown}".',
        " ".join(sentences(row, "pages")[1:]),
        sentences(row, "fix")[-1],
    )
    return render(
        cat="how-to", slug="fix-invalid-hreflang-codes",
        title="Invalid hreflang codes: the rule, and what is not checked",
        desc=("What makes an hreflang value invalid, how Docket reports it, "
              "and what the audit can test."),
        h1="hreflang values that are not valid language codes",
        crumb='<a href="/">Docket</a> / <a href="/how-to/">Fix it</a> / Invalid hreflang codes',
        body=body,
        published="2026-09-16",
        modified="2026-12-03",
        faq=[
            ("Is en-UK a valid hreflang value?",
             "No. The region subtag comes from the country standard, where the United Kingdom "
             "is GB, and the IANA language subtag registry has no UK "
             "region record. Google's own documentation says region codes outside that standard are "
             "not supported, so do not expect en-uk to connect the page to anything."),
            ("Does hreflang have to be uppercase for the country?",
             "No. The standard states that language tags and their subtags are to be treated as "
             "case insensitive at all times. Uppercase regions are a recommended convention, "
             "not a requirement, and af-za and af-ZA are the same tag. Docket reports neither."),
            ("Why does Docket say it does not recognize a language code I know is real?",
             "Because its language table is two-letter only, and some languages have no "
             "two-letter form: Cebuano is the usual example. That finding is a notice carrying "
             "a tool-limit flag: it scores nothing and stays off the fix list, because it is a "
             "statement about the tool rather than about your markup."),
            ("Is a deprecated language subtag like in-ID broken?",
             "It is out of date rather than broken. The registry marks it deprecated and names "
             "the current subtag, id for Indonesian. Whether a given search engine still honors "
             "the old form cannot be measured from outside, so Docket reports it at LOW as a "
             "tidy-up and makes no claim about what any engine does with it."),
            ("Will Docket catch every invalid country code in my hreflang tags?",
             "Some regions get a notice because they are missing from the audit's country "
             "list. Check the current registry before editing one of those tags."),
            ("Does Docket read hreflang from my XML sitemap?",
             "Not in this check. The values it judges come from link rel=alternate elements in "
             "the HTML it crawled. Google also supports hreflang in an HTTP Link header and in "
             "XML sitemap annotations, and a site declaring them that way gets no finding here "
             "rather than a clean result."),
        ],
    )


BUILDERS = [hreflang_codes]


def build_all() -> list:
    return [b() for b in BUILDERS]


if __name__ == "__main__":
    for p in build_all():
        print(p)
