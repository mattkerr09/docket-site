#!/usr/bin/env bash
# Build, gate, and publish docketseo.app.
#
# Deploys by pushing site/ to the `gh-pages` branch, which GitHub Pages serves
# directly. This replaced an Actions workflow that failed three times in a row
# with "The job was not acquired by Runner of type hosted" — runner starvation
# on GitHub's side, unrelated to anything in this repo, and each failure sat in
# the queue for 15+ minutes before giving up. `timeout-minutes` does not help:
# it bounds execution, not queue wait.
#
# A hosted runner was never needed here. The site is static, and the build and
# the quality gate both run locally in under a second. The workflow remains in
# .github/workflows/ as a fallback and no longer sits on the critical path.
set -euo pipefail

cd "$(dirname "$0")/.."
bash scripts/deploy_main_guard.sh
PY="${PYTHON:-python3}"
SITE_BASE=$("$PY" -c 'import sys; sys.path.insert(0, "scripts"); from brand import BASE; print(BASE)')

# The update brake: no deploy while it holds Docket, except the roll-forward (scripts/brake_guard.sh).
"$PY" scripts/test_brake_guard.py >/dev/null || { echo "  the brake guard's own test failed; refusing to deploy"; exit 1; }
# No update file names a new version before a buyer's whole job was done on that exact file (scripts/feed_guard.sh).
"$PY" scripts/test_feed_guard.py >/dev/null || { echo "  the update-file guard's own test failed; refusing to deploy"; exit 1; }
# The AI assistants landing page: its tag list, the email box in both states (off ships nothing) and the privacy text.
"$PY" scripts/test_connector_landing.py >/dev/null || { echo "  the AI assistants landing test failed; refusing to deploy"; exit 1; }
# The Public Site Check page: switched off writes nothing; switched on, the 15 criteria, the limits and the proof line.
"$PY" scripts/test_public_site_check_page.py >/dev/null || { echo "  the Public Site Check page test failed; refusing to deploy"; exit 1; }
source scripts/brake_guard.sh
source scripts/feed_guard.sh
docket_brake_guard || exit 1

# A gate that requests a live hub or GitHub URL can lose to a read timeout (seen twice on
# the contact gate and once on the download-path gate, each passing on the next run). Those
# two get one more try before they stop a deploy. A real fault fails both times.
retry_once() { "$@" || { echo "  (first attempt failed; trying once more)"; sleep 5; "$@"; }; }

echo "==> build"
# DOCKET_DEPLOY=1 is what licences build.py to write data/build-id.txt, the
# anchor the deployed-matches-committed gate compares the live build against.
# Any other build writes it to a scratch path so the checkout stays clean.
DOCKET_DEPLOY=1 "$PY" scripts/build.py >/dev/null
"$PY" scripts/verify_offer_matches_clock.py --self-test || exit 1
"$PY" scripts/verify_offer_matches_clock.py || exit 1

echo "==> release churn gate"
"$PY" scripts/release_churn_gate.py || exit 1

echo "==> em-dash gate"
# Matthew, 2026-10-05: everything public reads as a person wrote it; the content
# standard (the content standard rule 11) names em-dash chains. 45
# pages carried 192 visible em-dashes on 2026-10-08 after two passes had cleared
# most of them, because nothing stopped new ones arriving. This refuses to push
# a page with one. It reads HTML with a real parser, so a comment is skipped
# however it is written (a ">" inside one fooled Crisp's regex stripper).
python3 scripts/verify_no_em_dash.py || { echo "  refusing to deploy: rewrite the em-dashes above"; exit 1; }

echo "==> template-leak gate"
# 2026-11-07: the privacy page printed f-string code; no other gate reads prose for generator code.
"$PY" scripts/verify_no_template_leak.py || { echo "  refusing to deploy: a page prints its own template code"; exit 1; }

echo "==> internal-names gate"
"$PY" scripts/test_no_internal_names_in_page_heads.py || { echo "  refusing to deploy: a page head names one of our own teams or rules"; exit 1; }

echo "==> derived-number gate"
# The Index published 30% over a 26% dataset because a correction updated the
# prose and not the stored aggregate. This refuses to ship a measurement that
# was typed rather than derived, which is the only version of that bug that
# cannot be caught by reading.
"$PY" scripts/verify_numbers.py

echo "==> derived-data freshness gate"
# verify_numbers.py refuses a number that was typed. It cannot see a number
# that was derived from a dataset nobody rebuilt: the prose and the data agree
# with each other and both are stale. /learn/audit-tool-accuracy/ shipped
# "17 of the 35 test files" for six days against a repo with 74 of 145.
"$PY" scripts/verify_derived_data.py

echo "==> collector gate"
# The October 2026 survey ran under Python 3.9, whose urllib does not follow an HTTP 308
# redirect, and read 108 robots.txt files as "no robots.txt". This serves real redirects
# from a local server (no third-party host) and asserts the collector reads through each,
# on whatever Python runs this gate; the collector itself refuses to collect below 3.11.
"$PY" scripts/collect_ai_directives.py --self-test

echo "==> recordings gate"
# The home page showed a 1.3.94 recording ("136 pages, 112 seconds") while the
# build audited 152 pages in about 54: no gate compared a recording with the
# build it claims to show. Re-record with docket-app/scripts/record_hero.mjs and
# record_demo.mjs (--site) when this fails.
if ! python3 scripts/verify_recordings_fresh.py --self-test; then
  echo "FAIL  a front-page recording is older than the build it claims to show"
  exit 1
fi

echo "==> corrections gate"
# /learn/what-docket-got-wrong/ says "fixed in <release> on <day>" and names the
# tests that hold each fix. Each release must be a published GitHub release on
# that day, with a commit and tracked tests in the app repo, and on the built page.
if ! python3 scripts/verify_corrections.py --self-test; then
  echo "FAIL  the corrections page does not match the releases it describes"
  exit 1
fi

echo "==> quality gate"
# Runs against the built HTML. A failure here must stop the deploy: this is the
# only thing standing between a bad edit and the live site.
"$PY" scripts/lint.py site

echo "==> selling-words gate"
# Matthew, 29 December 2026: no page goes out that lost a fact, price, rival name or heading without the CEO's row.
"$PY" -B "$HOME/ops/bin/ceo/selling-pages.py" --before checkengineseo.com site || { echo "  refusing to deploy: selling pages are red"; exit 1; }

echo "==> contact gate"
# The footer advertised hello@scoutseo.app on all 25 pages and the domain has
# no MX record, so every message anyone sent bounced to them silently. A dead
# mailbox is worse than a broken link: a 404 tells the visitor it failed. This
# resolves every mailto domain and requests every advertised contact URL.
retry_once "$PY" scripts/verify_contact.py

echo "==> competitive-claim gate"
# The homepage said "Four things crawler tools ignore" — unsourced, undated, on
# the page with more traffic than every /vs/ page combined, and wrong on its
# sharpest point: Screaming Frog's user guide describes switching user-agent and
# following that agent's robots.txt directives, which is the AI-crawler question
# we said it ignored. Every comparison page quotes its source; this makes the
# rest of the site meet the same standard.
"$PY" scripts/verify_competitive_claims.py
"$PY" scripts/test_claims_baseline.py || exit 1

echo "==> structured data gate"
# FAQPage questions and answers, Article headlines and dates may only say what the reader can see (Google's
# structured-data guidelines). A sister site found 34 pages breaking this on 19 October 2026; this one was clean.
"$PY" scripts/verify_structured_data_matches_page.py --self-test
"$PY" scripts/verify_structured_data_matches_page.py

echo "==> claim freshness gate"
# A claim set whose date only gets older is the stale-date problem the gate above cannot see (19 October 2026: four
# of five sets read in August or mid-September had changed underneath us). Over 30 days: listed, to be re-read on the
# Monday search-health pass. Over 45 days: the deploy stops.
"$PY" scripts/verify_claim_freshness.py --self-test
"$PY" scripts/verify_claim_freshness.py

echo "==> checkout gate"
# Every "Buy Docket · $79 once" button points at one Polar checkout link and
# nothing checked it still existed, still belonged to the right organisation,
# still sold the right product or still charged $79. The app-side guard that was
# supposed to cover the organisation had never run once — it needed a token this
# machine has never had — and was wrong the whole time: it expected
# kerr-and-company-llc while the money goes to docketseo. Polar renders all
# three facts into the public checkout page, so this needs no token.
"$PY" scripts/verify_checkout.py || exit 1
"$PY" scripts/test_verify_checkout_list_price.py || exit 1

echo "==> price-claim gate"
# The download page said "v1.1.0 is free … the $79 applies from v1.0" on a live
# site selling v1.1.0. Both halves were written when BETA_FREE was True and the
# release was 0.1.x; flipping the flag updated the constant and left five
# hand-written copies of the same claim across about, two comparison pages, the
# SaaS page and the download page. A site selling an instrument for catching
# stale copy cannot be the counterexample on its own pricing page.
"$PY" scripts/verify_price_claims.py || exit 1
echo "==> founding-offer gate"
# The sale has ended. Check the built site for founding or sale copy, the old
# code, the sale bar's mount and the founding block in offer.json. Any hit
# stops the deploy. This check runs offline.
# The regression test checks that the site and checkout gates reject the old
# sale and that the sale gates run before publishing.
"$PY" scripts/verify_founding_offer.py --self-test || exit 1
"$PY" scripts/verify_founding_offer.py || exit 1
# Run the closed-sale and launch copy checks on the built site.
"$PY" scripts/test_closed_sale_gates_1203.py || exit 1
"$PY" scripts/test_thank_you_sale_lines.py || exit 1
"$PY" scripts/test_update_notes_sale_line.py || exit 1
"$PY" scripts/test_platform_feeds.py || exit 1
"$PY" scripts/test_node_guard.py || exit 1
"$PY" scripts/test_sale_strip.py || exit 1

"$PY" scripts/test_thank_you_open_app.py || exit 1
"$PY" scripts/test_bundle_sale_price.py || exit 1
"$PY" scripts/test_launch_copy_contract.py || exit 1
echo "==> capability-claims gate"
"$PY" scripts/verify_capability_claims.py || exit 1

echo "==> brand asset gate"
# Three different marks across four files, found by opening them: the favicon
# was the desktop app's indigo, and icon.png and og.png were still the orange
# Scout diamond from before the rename — og.png being the picture every shared
# link of this site had been showing. lint.py reads HTML, visual_check.py
# asserts computed CSS and verify_live.py checks files are served; a served
# file that is the wrong picture passes all three, because nothing read a
# pixel. This re-renders all four from the --brand token and compares.
"$PY" scripts/render_brand_assets.py --check || exit 1

echo "==> claim-source gate"
# Every claim about a rival cites a page and nothing ever fetched one. A
# citation to a page that is gone looks checkable and is not, which is the decay
# verify_competitive_claims.py says it exists to catch — happening to itself.
# A refusal is not a dead link: Ahrefs and Semrush answer 403 to scripts and
# serve readers fine, so refusals are reported and pass. Only 404/410 fails.
# Before anything here requests a live URL: our own hosts are never fetched
# by the third-party checkers, a hub link gets one unfollowed HEAD, and a
# redirected HEAD stays a HEAD (CEO, 2026-10-01: robot GETs of 11 Buy and
# 7 Download links). A planted hub link, with a control; no network.
"$PY" scripts/own_hosts.py --self-test || exit 1
"$PY" scripts/verify_claim_sources.py || exit 1

echo "==> third-party gate"
# This site published a page-by-page audit of a named delicatessen — the domain,
# 33 page URLs, their titles and per-page risk scores — at a public URL and in
# a public repo. Nobody asked us to. The result was flattering, which is not a
# defence: it was flattering that week, and the consent was never there.
#
# "Do not name private parties who never asked to be audited" was a rule in a
# prompt, which means it held for as long as someone remembered it. Now it fails
# a build.
"$PY" scripts/verify_no_named_third_parties.py

echo "==> monthly-form gate"
"$PY" scripts/test_monthly_box.py || exit 1

echo "==> monitoring-caveat gate"
"$PY" scripts/verify_monitoring_caveat.py

echo "==> action gate"
"$PY" scripts/verify_action.py

echo "==> positioning gate"
# brand.positioning fired on this site on 2026-09-15, on every page carrying a
# description: beyond the brand name, no word reached the share of pages the
# check asks for. The fix was editorial — twelve descriptions rewritten around
# "Docket audits your site on your own Mac" — and an editorial property decays
# without anything saying so. This runs the shipped check, not a copy of it.
"$PY" scripts/verify_positioning.py

echo "==> link-graph gate"
# data/link-equity.json is a measurement of this site, published through
# facts.py by /learn/internal-link-equity/. It was generated by a command that
# existed only in a terminal, so nothing could tell whether it still described
# the site. This recomputes the graph and fails if the dataset has drifted —
# the same fix the article itself argues for, applied to the article's own data.
"$PY" scripts/verify_link_graph.py

echo "==> visual gate"
# lint.py reads HTML and counts braces. Neither can answer "what colour is this
# link, finally" — and two stray braces once silently deleted the rule that
# coloured every link in every article, and the rule that drew the homepage
# hero. This renders the built pages in WebKit and asserts computed values.
#
# It self-tests first: both historical bugs are injected into throwaway copies
# and the gate must fail on each. A gate that has never been seen to fail is
# not evidence of anything, and both of those bugs shipped past a green build.
"$PY" scripts/visual_check.py --self-test
"$PY" scripts/visual_check.py

echo "==> updater gate"
"$PY" scripts/verify_updater.py || exit 1

# Every gate above this line checks something local. This one checks the
# release the page points at, which is published by a different command in a
# different repository at a different moment — and was the only thing the
# download page cannot function without that nothing verified before going
# live. verify_live.py does check it, afterwards, by hand, once the broken
# page is already public.
echo "==> release gate"
"$PY" scripts/verify_release_assets.py || exit 1

# The customer's path: the link on the page, not the tag in a variable.
#
# Every other release gate starts from an artifact somebody already knew was
# right -- dist/, the tag, the manifest. None of them reads a URL off the
# rendered page, so a stale button or a checksum file from the previous release
# leaves every one of them green. Cheap tier here; `--full` downloads the DMG
# and is for a release rather than a deploy.
echo "==> download-path gate"
"$PY" scripts/verify_download_links.py --self-test || exit 1
"$PY" scripts/verify_download_links.py || exit 1
retry_once "$PY" scripts/verify_download_path.py || exit 1

if [ -f scripts/publish_knowledge.py ]; then
  echo "==> knowledge feed gate"
  "$PY" scripts/publish_knowledge.py
fi

# CNAME lives in site/ so it survives into the deployed branch root. Without it
# GitHub drops the custom domain on the next deploy and docketseo.app 404s.
if [ ! -f site/CNAME ]; then
  echo "FAIL — site/CNAME is missing; deploying would drop the custom domain" >&2
  exit 1
fi

# ⚠️ `data/build-id.txt` COMMITS WITH THE SITE, AND IT DID NOT FOR THREE HOURS.
# This step staged `site` only. But the build that just ran under
# DOCKET_DEPLOY=1 also rewrote `data/build-id.txt` — the anchor the
# served-equals-committed gate compares against — so every deploy left that file
# modified and never staged, and the portfolio checklist row read
# "FAIL docket-site: served == committed, clean, pushed — 1 modified" on the
# hour, every hour.
#
# Nothing was wrong with the site or the id: the worktree value matched what the
# CDN was serving exactly. The anchor was simply never committed, so the gate
# compared the deploy before last. An anchor nobody commits is not an anchor.
#
# It also is not the gating change it was mistaken for — `DOCKET_DEPLOY=1` has
# gated the write since it was added; the write was landing and the commit was
# not. Diagnosed 2026-09-16 by reading `git show HEAD:data/build-id.txt` against
# the worktree and the live page rather than by re-reading build.py.
if [ -n "$(git status --porcelain site data/build-id.txt)" ]; then
  echo "==> committing rebuilt site and build-id anchor"
  git add site data/build-id.txt
  git commit -qm "${1:-site: rebuild}"
fi

echo "==> phone Buy gate"
# On an iPhone screen the price and Buy come first on /pricing/, the chat button never covers a price or a Buy link, and
# no page tested slides sideways. One retry: it loads the live chat button.
"$PY" scripts/test_phone_buy_and_chat.py || "$PY" scripts/test_phone_buy_and_chat.py || exit 1

echo "==> top Buy gate"
# Every crawler, check and survey guide has one line and a priced Buy straight after its answer, and keeps the one at the foot.
"$PY" scripts/test_top_buy.py || exit 1

echo "==> updater mirror cache gate"
"$PY" scripts/verify_updates_mirror.py --offline || exit 1

# These four read only the built pages and the source, so they run before anything is published: on 2026-12-25 the
# version-string gate refused a page after the site was already live.
echo "==> version-string gate"
"$PY" scripts/verify_version_strings.py

# Same family as the gate above it: a string the site publishes must come from
# somewhere, not from a default. `render()` used to emit
# `dateModified = modified or published`, so 58 of 59 dated pages claimed they
# were last modified on the day they were published — 41 of them on a date no
# article ever chose.
echo "==> dateline gate"
"$PY" scripts/verify_datelines.py

echo "==> media-box gate"
"$PY" scripts/verify_media_boxes.py

echo "==> no-internal-names gate"
"$PY" scripts/verify_no_internal_names.py || exit 1

echo "==> vendor-match gate"
# The site takes the money and the app validates the key. If those name
# different vendors, a customer pays and the app refuses what they were sent.
# Every other money gate stays green through that: the checkout gate checks the
# price, the download gate checks reachability, and neither knows which vendor
# the binary behind the link will accept a key from.
if ! python3 scripts/verify_vendor_match.py; then
  echo "FAIL  vendor mismatch between the site and the build being shipped"
  exit 1
fi

# Asked again: a hold placed while this deploy was building must not be published over.
docket_brake_guard || exit 1

echo "==> buyer-job gate"
buyer_job_guard "HEAD:site/" || exit 1

echo "==> push main"
git push -q origin main

echo "==> publish site/ to gh-pages"
git branch -D gh-pages-tmp >/dev/null 2>&1 || true
# One new commit holding the built site/ folder, on top of what is published now. `git subtree split` did the same by
# replaying every commit on main (2,316 on 22 Dec 2026), which took over 20 minutes of every publish on a busy Mac.
PUBLISHED=""
if git fetch -q origin +refs/heads/gh-pages:refs/remotes/origin/gh-pages 2>/dev/null; then
  PUBLISHED="$(git rev-parse --verify -q refs/remotes/origin/gh-pages)"
  # A publish that carried updater files has them in its last commit only; building on the one before keeps them out of history.
  if git cat-file -e "$PUBLISHED:updates" 2>/dev/null; then PUBLISHED="$(git rev-parse --verify -q "$PUBLISHED^" || true)"; fi
fi
PAGES="$(git commit-tree "HEAD:site" ${PUBLISHED:+-p "$PUBLISHED"} -m "${1:-site: rebuild}")"
[ -n "$PAGES" ] || { echo "FAIL  could not make the commit to publish" >&2; exit 1; }
git branch gh-pages-tmp "$PAGES"
"$PY" scripts/stage_updates_mirror.py --publish gh-pages-tmp
docket_brake_guard || exit 1
# Once more on the exact files that go out: staging the mirror may have changed them.
buyer_job_guard "gh-pages-tmp:" || exit 1
git push -qf origin gh-pages-tmp:gh-pages
git branch -D gh-pages-tmp >/dev/null

echo "==> live updater mirror gate"
"$PY" scripts/verify_updates_mirror.py --live || {
  echo "FAIL  updater mirror bytes did not reach Pages. The push has already completed." >&2
  exit 1
}

# The gap nothing watched. Every gate above checks the BUILD; this is the only
# one that checks the build reached a reader. On 2026-08-17 two merged, green,
# fully-gated commits sat undeployed and the site served neither of them.
# bookbreaker.bet served "0.1.0 is out" on 116 pages while /download/ handed
# over 0.1.2, because the version was typed inline in a banner. Docket ships
# several times an hour, so this is the same accident waiting for the same
# conditions.
echo "==> source-watch gate"
# Docket sells being current, so the feed going stale is a product defect rather
# than a chore. This only FAILS when the feed has been untouched past its window
# AND the sources it cites have actually moved — a gate that fires on every
# cosmetic change to someone else's blog is one nobody reads.
if ! python3 scripts/watch_sources.py; then
  echo "FAIL  the knowledge feed is overdue and its sources have changed"
  exit 1
fi

echo "==> pixel/disclosure gate"
# render.py has demanded this in a comment for weeks: "Dark is a claim that has
# to be tested in both directions". The dangerous half is the one nobody writes
# — a gate that only proves the DARK case passes forever, including on the day
# someone sets the id and forgets the privacy policy.
if ! python3 scripts/verify_pixel.py; then
  echo "FAIL  the tracker's state and its disclosure do not agree"
  exit 1
fi

echo "==> privacy-scripts gate"
# Every script the built pages load is counted and named on the privacy page.
# It said five while the front page loaded six (the founding-offer bar).
if ! python3 scripts/verify_privacy_scripts.py --self-test; then
  echo "FAIL  the privacy page does not list what the site loads"
  exit 1
fi

echo "==> sibling-link gate"
# outlier.host lost its Bing impressions (45-89 a day, then 0) within a day of a
# block of links to every sibling domain reaching 171 of its pages. This site
# carried the same block on all 155. Only /about/ may link a sibling domain.
if ! python3 scripts/verify_sibling_links.py --self-test; then
  echo "FAIL  a page links a sibling domain; Bing reads that as a link scheme"
  exit 1
fi

echo "==> hub-link nofollow gate"
# The hub's /buy and /dl links are redirects to our checkout and the release file.
# They carry rel="nofollow" (render.py adds it); this refuses a page that slipped by.
if ! python3 scripts/verify_hub_nofollow.py --self-test; then
  echo "FAIL  a built page links the hub's /buy or /dl without rel=nofollow"
  exit 1
fi

echo "==> deployed-build gate (waits for the CDN)"
"$PY" scripts/verify_deployed.py --wait 300

echo "==> done — $SITE_BASE (propagation takes a minute)"
echo
echo "    verify what the CDN is actually serving, once it has propagated:"
echo "      python3 scripts/verify_live.py"
