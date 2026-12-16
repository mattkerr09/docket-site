#!/usr/bin/env python3
"""Offline checks for the branded report, its preview and both walkthroughs."""
from datetime import date, timedelta
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

import make_sample_report as sample

sys.path.append(str(Path(__file__).resolve().parent / "articles"))
import learn
import pages


SITE = sample.ROOT / "site"
RUN = json.loads(sample.SAMPLE_RUN.read_text())
PDF = RUN["branded_pdf"]
REPORT = SITE / PDF["src"].lstrip("/")
NEXT_DATE = (date.fromisoformat(RUN["report_date"]) + timedelta(days=1)).isoformat()


class AgencySampleTests(unittest.TestCase):
    def test_replace_previous_report(self):
        raw = REPORT.read_bytes()
        with TemporaryDirectory() as tmp:
            assets = Path(tmp)
            other = assets / "docket-sample-report.pdf"
            other.write_bytes(b"keep")
            for day in (RUN["report_date"], NEXT_DATE):
                info = sample.write_branded_pdf(raw, day, assets)
                name = f"agency-sample-{day}.pdf"
                self.assertEqual(info, {"src": "/assets/" + name, "pages": PDF["pages"]})
                self.assertEqual(list(assets.glob("agency-sample-*.pdf")), [assets / name])
                self.assertEqual((assets / name).read_bytes(), raw)
            self.assertEqual(other.read_bytes(), b"keep")

    def test_without_pypdf_counts_pages_but_not_the_page_tree(self):
        with TemporaryDirectory() as tmp, patch.dict(sys.modules, {"pypdf": None}):
            info = sample.write_branded_pdf(b"/Type /Pages /Type /Page /Type/Page", NEXT_DATE, Path(tmp))
            self.assertEqual(info["pages"], 2)

    def test_cover_uses_the_saved_report_and_records_it(self):
        score = Mock(overall=89, total_findings=34)
        score.to_dict.return_value = {"grade": "B", "counts": {}}
        result = SimpleNamespace(score=score, finished_at=0, duration=32, crawl=SimpleNamespace(pages=[]))
        words = SimpleNamespace(local_date=lambda _: NEXT_DATE)
        with TemporaryDirectory() as tmp, patch.dict(sys.modules, {"seo_engine.words": words}):
            assets = Path(tmp)
            run_path = assets / "sample-run.json"
            cover = Mock(width=1280, height=972)
            with patch.multiple(sample, SAMPLE_RUN=run_path, COVER=assets / "cover.webp",
                                BRANDED_COVER=assets / "branded.webp"), \
                    patch.object(sample, "_cover_still", return_value=cover) as still:
                sample.write_cover(result, assets / "original.pdf", RUN["engine"], REPORT.read_bytes())
            run = json.loads(run_path.read_text())
            self.assertEqual(list(run)[-1], "site_brand")
            saved = assets / f"agency-sample-{NEXT_DATE}.pdf"
            self.assertEqual(run["branded_pdf"], {"src": "/assets/" + saved.name, "pages": PDF["pages"]})
            still.assert_called_with(saved)
            self.assertEqual(saved.read_bytes(), REPORT.read_bytes())

    def test_recorded_report_and_built_links(self):
        self.assertEqual(REPORT, SITE / "assets" / f"agency-sample-{RUN['report_date']}.pdf")
        self.assertTrue(REPORT.is_file())
        if PdfReader is None:
            count = len(re.findall(rb"/Type\s*/Page\b", REPORT.read_bytes()))
        else:
            count = len(PdfReader(REPORT).pages)
        self.assertEqual(PDF["pages"], count)
        agency = (SITE / "for/agencies/index.html").read_text()
        learn_page = (SITE / "learn/ai-search-visibility/index.html").read_text()
        links = re.compile(r'href="([^"]*agency-sample-[^"]*\.pdf[^"]*)"')
        self.assertEqual(links.findall(agency), [PDF["src"]] * 2)
        self.assertEqual(links.findall(learn_page), [PDF["src"] + "#page=16"])
        self.assertIn(f"({count}-page PDF)", agency)

    def test_next_recording_needs_review_even_with_a_matching_file(self):
        src = f"/assets/agency-sample-{NEXT_DATE}.pdf"
        count = PDF["pages"] + 1
        with TemporaryDirectory() as tmp, patch.object(pages._R, "SITE", Path(tmp)), \
                patch.object(pages, "_json") as data, patch.object(pages, "render") as agency, \
                patch.object(learn, "render") as guide:
            report = Path(tmp) / src.lstrip("/")
            report.parent.mkdir()
            report.touch()
            data.loads.return_value = dict(RUN, report_date=NEXT_DATE, branded_pdf={"src": src, "pages": count})
            for build in (pages.for_agencies, learn.ai_search_visibility):
                with self.assertRaisesRegex(SystemExit, "the agency walkthrough"):
                    build()
            with patch.object(pages, "AGENCY_WALKTHROUGH_SAMPLE", NEXT_DATE):
                pages.for_agencies()
                learn.ai_search_visibility()
            body = agency.call_args.kwargs["body"]
            self.assertEqual(body.count(f'href="{src}"'), 2)
            self.assertIn(f"({count}-page PDF)", body)
            self.assertIn(f'href="{src}#page=16"', guide.call_args.kwargs["body"])

    def test_both_builders_reject_stale_or_missing_reports(self):
        for module, build in [(pages, pages.for_agencies), (learn, learn.ai_search_visibility)]:
            for change in ({"report_date": NEXT_DATE}, {"branded_pdf": None},
                           {"branded_pdf": dict(PDF, src="/assets/../index.html")}):
                run = {**RUN, **change}
                with self.subTest(page=build.__name__, change=change), \
                        patch.object(pages, "_json") as data, patch.object(module, "render") as render:
                    data.loads.return_value = run
                    message = (f"the agency walkthrough describes the {RUN['report_date']} sample; "
                               f"rewrite it for {run['report_date']} and move the constant")
                    with self.assertRaisesRegex(SystemExit, re.escape(message)):
                        build()
                    render.assert_not_called()

    def test_missing_file_stops_the_walkthrough(self):
        with TemporaryDirectory() as tmp, patch.object(pages._R, "SITE", Path(tmp)):
            with self.assertRaisesRegex(SystemExit, "the agency walkthrough"):
                pages.agency_sample_run()


if __name__ == "__main__":
    unittest.main()
