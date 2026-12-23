"""A free check for business mentions in AI answers."""
from pathlib import Path

from articles.tools_free import audit_next
from render import PHONE_DOWNLOAD_BLOCK, render

#: The Worker in workers/ai-visibility-check. It says when it is closed, so the page has no switch of its own.
ENDPOINT = "https://ai-visibility-check.kerrco.workers.dev/check"


def build() -> Path:
    body = BODY.replace("__ENDPOINT__", ENDPOINT).replace("__NEXT__", audit_next(
        "tools-ai-visibility", what="one question to each model", heading="Give AI assistants a site they can read",
        phone=PHONE_DOWNLOAD_BLOCK,
        summary="The free app gives you your score, every problem by name and the worst one fixed in full. "
                "Buy once and every other fix opens, written out in the order to do them."))
    return render(
        cat="tools", slug="ai-visibility-checker",
        title="Free AI visibility checker for local businesses",
        desc="See if models from OpenAI and Anthropic name your business when asked who to recommend for your kind of work in your city.",
        h1="Do ChatGPT and Claude name your business?",
        crumb='<a href="/">Docket</a> / <a href="/tools/">Tools</a> / AI visibility checker',
        body=body,
        published="2026-12-23",
        schema_type="WebPage",
        browser_only=True,
    )


BODY = """
<p class="lede">See if models from OpenAI and Anthropic name your business when asked who to
recommend for your kind of work in your city. Enter your business name, city and type of work
to run the free check.</p>

<style>
.visibility-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,13rem),1fr));gap:1rem}
.visibility-form .btn{margin-top:1rem;font:inherit;font-weight:700;padding:.8rem 1.4rem}
.visibility-form .table-note{margin:.9rem 0 0;font-size:var(--t-sm)}
.visibility-form .btn:disabled{opacity:.6;cursor:default;transform:none}
.visibility-form .visibility-status{margin:.75rem 0 0;overflow-wrap:anywhere}
.visibility-form .visibility-status,.visibility-form .visibility-status p{color:var(--text)}
.visibility-form .visibility-status p{margin:.45rem 0 0}
#checker-next{border-color:var(--brand);padding:1.2rem 1.3rem}
#checker-next h2{margin:0 0 .5rem;font-size:var(--t-xl)}
#checker-next .buy-block .hero-cta{align-items:stretch;gap:.7rem}
#checker-next .buy-block .hero-cta>*{margin:0}
#checker-next .price-line{font-weight:600;color:var(--text)}
#checker-next .buy-btn .offer-slot{display:none}
#checker-next .phone-download .hero-cta{margin-top:.6rem}
@media(max-width:700px){
  #checker-next .buy-block>.hero-cta .dl-mac,#checker-next .buy-block>.hero-cta .dl-win,#checker-next .intel-dl{display:none!important}
  #checker-next .buy-block .hero-cta>.btn,#checker-next .buy-block .hero-cta>.btn-ghost{width:100%;text-align:center}
}
</style>
<form class="checker-form visibility-form" id="visibility-form" method="post" data-endpoint="__ENDPOINT__">
  <div class="visibility-fields">
    <div>
      <label for="visibility-name">Business name</label>
      <div class="checker-row"><input id="visibility-name" name="name" type="text" required minlength="2" maxlength="80"></div>
    </div>
    <div>
      <label for="visibility-city">City or area</label>
      <div class="checker-row"><input id="visibility-city" name="city" type="text" required minlength="2" maxlength="80"></div>
    </div>
    <div>
      <label for="visibility-category">What you do</label>
      <div class="checker-row"><input id="visibility-category" name="category" type="text" placeholder="e.g. plumber" required minlength="2" maxlength="80"></div>
    </div>
  </div>
  <button class="btn" type="submit" disabled>Check my business</button>
  <p class="table-note">Your city and type of work go to OpenAI and Anthropic. Your business name does not.</p>
  <div class="visibility-status" id="visibility-status" role="status">Turn on JavaScript to run the check.</div>
</form>
__NEXT__

<h2>Why a mention matters</h2>
<p>Someone who needs a plumber can ask ChatGPT or Claude who works in their city. They might
ask a follow-up about weekend calls or the kind of repair they need. The names in that first
answer can give them a place to start. If they see your business, they can look you up and
decide whether to call.</p>
<p>A mention also lets you see how well the model knows your business. It may use an old name
or suggest you for work you stopped taking. Look at the other names, too. If the list is full
of suppliers and you repair things in people's homes, try the phrase a homeowner would use
when they need your help.</p>

<h2>How to read your result</h2>
<p>The check asks the two model families through their APIs. Those are the services that
let this checker send a question to each model and get a reply. Both get the same question
about your type of work and your area. The checker compares each answer with the name you
entered. If an answer has other names, you can see up to three of them.</p>
<p>Read each result as one answer to one question. Your own ChatGPT or Claude session can
use a different model, your chat history or a web search. Those details can change what you
see there. Answers vary from run to run, too. A repeat check with the same details may show
a recent result for up to a week.</p>
<p>An answer can miss a real business or name one that's closed. Use the list as a clue about
what to look up next. If a model leaves your business out, try a nearby area you serve or
a service you want more people to find. “Could not check” means the model gave no names.
Check your city and type of work and try again. “Unavailable” means the checker did not
get a usable reply.</p>
<p>Use the name a customer would see on your sign or listing. For the type of work, try
“bike repair” if that is what people ask for. “Bike shop” might bring back stores that sell
bikes, even if they send repair work somewhere else. Keep the same wording when you want
to compare checks over time.</p>

<h2>Help people find the right business</h2>
<p>Start with the name and address on your website and the listings people use to find you.
Check your hours and phone number while you're there. Fix old listings after a move or a
name change. If you work out of a van, say which places you serve. People need to know if
you'll come to them.</p>
<p>Read your recent reviews and look for the words people use for your work. A customer who
thanks you for fixing a leaking boiler gives readers more to go on than a star rating alone.
Ask customers to share what they hired you for and how it went, in their own words. Keep the
job details on your site just as clear.</p>
<p>Read the first screen of your home page on a phone. Can someone tell what you do and where
you do it? Put those facts in plain text. Then give common jobs a page of their own. Think
about the questions you hear on the phone. A page about boiler repairs could explain which
types you fix, what to do before calling and where you offer home visits.</p>

<h2>Free tools to check your site</h2>
<p>Use the <a href="/tools/ai-crawler-checker/">AI crawler checker</a> to see which crawlers
your robots.txt file allows in. If they can get in, try the
<a href="/tools/website-checker/">free website checker</a> to look for broken links and pages
with missing titles. Use the <a href="/tools/meta-tag-checker/">title and meta tag checker</a>
to see if a page title gives people enough detail to choose it in search. Start with your
home page and the page for the work you most want people to find.</p>

<script>
(function () {
  const form = document.getElementById('visibility-form');
  const endpoint = form.dataset.endpoint;
  if (!endpoint || !window.fetch) return;

  const button = form.querySelector('button');
  const status = document.getElementById('visibility-status');
  const labels = { openai: 'OpenAI', anthropic: 'Anthropic' };
  const verdicts = { named: 'Named', 'not named': 'Not named', unclear: 'Could not check', unavailable: 'Unavailable' };
  button.disabled = false;
  status.textContent = '';

  form.addEventListener('submit', async function (event) {
    event.preventDefault();
    if (button.disabled) return;
    button.disabled = true;
    status.textContent = 'Checking both model families…';

    try {
      const fields = Object.fromEntries(new FormData(form));
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(fields)
      });
      const data = await response.json();
      if (!response.ok) {
        status.textContent = data.error || (data.open === false ? 'The checker is resting right now. Try again later.'
          : 'The check could not run. Try again later.');
        return;
      }

      const lines = Object.entries(labels).map(function ([family, label]) {
        const result = data.results[family];
        const line = document.createElement('p');
        line.textContent = label + ': ' + verdicts[result.status] + '.';
        if (result.others.length) line.textContent += ' Other names: ' + result.others.slice(0, 3).join(', ') + '.';
        return line;
      });
      const checked = document.createElement('p');
      checked.textContent = 'Checked ' + fields.name.trim() + ' for ' + fields.category.trim() + ' in ' + fields.city.trim() + '.';
      const note = document.createElement('p');
      note.textContent = 'Answers vary from run to run.';
      status.replaceChildren(checked, ...lines, note);
      const next = document.getElementById('checker-next');
      if (next) next.hidden = false;
      if (window.plausible) window.plausible('Checker', { props: { tool: 'ai-visibility' } });
    } catch {
      status.textContent = 'The checker could not be reached. Try again later.';
    } finally {
      button.disabled = false;
    }
  });
})();
</script>
"""
