"""HTML for the dated tool facts; page-specific advice stays in each article."""
from html import escape

from best_compared_sources import OWNERSHIP, READ, ordered
from comparisons import source_link

# The hub and free-tools guide still cite their original readings.
_FREE_GUIDES_READ = '20 November 2026'


def disclosure(*, read=_FREE_GUIDES_READ):
    return f'<p class="ownership">{OWNERSHIP.replace(READ, read)}</p>'


def method(feature, extra='', *, read=_FREE_GUIDES_READ):
    return f'''<h2>How this comparison works</h2>
<p>We compare price for a year, the free version and its limit, whether the tool is desktop, cloud or a plugin, and {feature}.
The sources are each vendor's own pages, read on {read}. This is a comparison of stated facts, not a test score.</p>
<p>The order is free first, then lowest price for a year, with ties alphabetical. Within the free group, we use the entry paid year's price, with tools that state no paid price first.
Tools with an unknown yearly cost follow the priced tools in their group. Trials are not ongoing free versions.
We multiply a monthly price by twelve where no annual total is stated and label that calculation. Add-ons and per-client or per-report charges are marked. {extra}</p>'''


def table(tools, caption, read=READ):
    rows = []
    for t in ordered(tools):
        annual = ('Year cost not confirmed.' if t.annual is None else
                  f'Year comparison: ${t.annual:,.2f}.')
        links = ', '.join(source_link(label, url) for label, url in t.sources)
        rows.append(f'''<tr data-tool="{escape(t.name)}"><th scope="row">{escape(t.name)}</th>
<td>{escape(t.kind)}</td><td>{escape(t.free)}</td><td>{escape(t.feature)}</td>
<td>{escape(t.price)} {annual}</td><td>{links}. Read {read}.</td></tr>''')
    return f'''<div class="wrap-tbl"><table class="cmp"><caption>{caption}</caption>
<thead><tr><th scope="col">Tool</th><th scope="col">Where it runs</th><th scope="col">Free version and limit</th>
<th scope="col">Stated feature</th><th scope="col">Price and year comparison</th><th scope="col">Dated sources</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<p class="verified-note">Checked on {escape(', '.join(t.name for t in ordered(tools)))} own pages on {read}. Each row links the pages used.</p>'''


def checked(company, *sources, read=READ):
    links = ', '.join(source_link(label, url) for label, url in sources)
    owner = company + ("'" if company.endswith("s") else "'s")
    return (f'<p class="verified-note">Checked on {owner} own pages on {read}. '
            f'Sources: {links}.</p>')


def sections(tools, read=READ):
    return '\n'.join(f'''<section data-rival="{escape(t.name)}"><h2>{escape(t.name)}</h2>
<p>{escape(t.detail)}</p>
{checked(t.name, *t.sources, read=read)}</section>''' for t in ordered(tools))
