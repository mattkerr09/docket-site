"""The gate that keeps our file names and commit numbers off the pages catches both old lines, and leaves true words alone."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import verify_no_internal_names as gate  # noqa: E402

OLD = [
    "<p>Repeat readings are included, using <code>scripts/robots_2026_08_06.py (robots.py at app commit 07104ff)</code>.</p>",
    "<p><code>backend/seo_engine/checks/ai_visibility.py</code>, <code>citable_facts</code>, revision <code>0bb8e8d3</code>.</p>",
    "<p>(<code>unmeasurable_optout</code>, revision <code>0bb8e8d3</code>).</p>",
    "<p>pinned by <code>tests/test_finding_urls.py</code></p>",
    '<meta name="description" content="Read with scripts/robots.py">',
    '<script type="application/ld+json">{"text": "see backend/seo_engine/x"}</script>',
]
FINE = [
    "<p>using our 6 August 2026 robots.txt survey script.</p>",
    "<p>A revision 2 of the page, and a commit to publish. Colour #0bb8e8d3, order 20261225.</p>",
    '<script>var a="scripts/x.py"</script><style>/* backend/seo_engine */</style>',
    '<script src="/scripts/app.js"></script><p>robots.txt and sitemap.xml</p>',
]


def test_the_old_lines_are_refused():
    for page in OLD:
        assert gate.faults("checks/x/index.html", page), page


def test_true_words_pass():
    for page in FINE:
        assert not gate.faults("checks/x/index.html", page), page


def test_a_script_the_reader_saves_is_allowed_on_its_own_page_only():
    page = "<p>Run it as <code>python3 check.py</code></p>"
    assert not gate.faults("learn/what-is-claudebot/index.html", page)
    assert gate.faults("learn/other/index.html", page)
    assert gate.faults("learn/what-is-claudebot/index.html", OLD[0])


def test_the_deploy_runs_it_and_the_reading_gates_before_anything_is_published():
    lines = (Path(gate.__file__).parent / "deploy.sh").read_text(encoding="utf-8").splitlines()
    push = next(i for i, line in enumerate(lines) if line.startswith("git push"))
    for name in ("verify_no_internal_names", "verify_version_strings", "verify_datelines", "verify_media_boxes"):
        runs = [i for i, line in enumerate(lines) if f"scripts/{name}.py" in line and not line.lstrip().startswith("#")]
        assert len(runs) == 1 and runs[0] < push, (name, runs, push)
