"""Make the agency PDF offline from the recorded public sample.

Run once for the December sample. The recording kept the branded preview but
discarded the branded PDF. Only the cover has product artwork or a product
link. Use the matching engine's PDF primitives and the recording's placeholder
to typeset that band and credit, keeping the existing tagged report intact.
"""
from io import BytesIO
import json
from pathlib import Path
import sys

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, TextStringObject

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import app_path
from make_sample_report import placeholder_brand

app_path.on_path()
from seo_engine import __version__, report_pdf as pdf
from seo_engine.branding import jpeg_size


def build():
    run = json.loads((ROOT / "data/sample-run.json").read_text())
    assets = ROOT / "site/assets"
    original = PdfReader(assets / "docket-sample-report.pdf")
    brand = placeholder_brand()
    assert run["report_date"] == "2026-12-16" and run["engine"] == __version__ == "1.3.170"
    assert brand.name == run["branded_image"]["name"] and len(original.pages) == 18
    writer = PdfWriter(clone_from=original)
    cover = writer.pages[0]
    stream = cover.get_contents().get_data()
    heading = b"/H1 << /MCID 3 >> BDC"
    credit = b"/Artifact BMC\nBT\n0.4627 0.4902 0.5451 rg\n/F1 7.50 Tf"
    note = b"/P << /MCID 41 >> BDC"
    assert stream.count(heading) == stream.count(note) == 1 and stream.count(credit) == 2

    # Match the header and footer in report_pdf._draw_cover, including the
    # original note about external services and the first three structure IDs.
    doc = pdf.Document()
    page = doc.add_page()
    page.rect(0, doc.height - 150, doc.width, 150, fill=pdf.HEADER_BAND)
    w, h, components = jpeg_size(brand.logo_jpeg)
    key = doc.add_jpeg(brand.logo_jpeg, w, h, components)
    width = w * 30 / h
    page.image(key, pdf.MARGIN_X, doc.height - 81, width, 30, role="Figure",
               alt=brand.name + " brand mark")
    x = pdf.MARGIN_X + width + 12
    page.text(x, doc.height - 62, brand.name, pdf.BOLD, 11.5, pdf.WHITE, char_space=0.6)
    page.text(x, doc.height - 78, "SEO & MARKETING AUDIT", pdf.BODY, 8,
              pdf.rgb("#8b949e"), char_space=1.6)
    provenance = original.pages[0].extract_text().split(f"SEO {__version__}. ")[1].split("ABOUT THIS COPY")[0]
    footer = f"Prepared by {brand.name}. " + " ".join(provenance.split())
    for i, line in enumerate(pdf.wrap(footer, pdf.BODY, 7.5, doc.width - 2 * pdf.MARGIN_X)):
        page.text(pdf.MARGIN_X, pdf.MARGIN_BOTTOM - 10 - i * 10, line,
                  pdf.BODY, 7.5, pdf.INK_3, role="Artifact")
    parts = PdfReader(BytesIO(doc.render())).pages[0]
    header, separator, footer_bytes = parts.get_contents().get_data().partition(credit)
    assert separator and b"/MCID 2 " in header
    cover["/Resources"][NameObject("/XObject")] = parts["/Resources"]["/XObject"].clone(writer)
    cover["/Contents"].set_data(header + stream[stream.index(heading):stream.index(credit)]
                                + separator + footer_bytes + b"\n" + stream[stream.index(note):])

    # Remove the old product link from both the annotations and the tag tree.
    link = cover["/Annots"].pop().get_object()
    assert "report-footer" in link["/A"]["/URI"]
    tree = writer.root_object["/StructTreeRoot"]
    parents = tree["/ParentTree"]["/Nums"]
    index = parents.index(link["/StructParent"])
    elements = tree["/K"][0].get_object()["/K"]
    elements.remove(parents[index + 1])
    del parents[index:index + 2]
    elements[0].get_object()[NameObject("/Alt")] = TextStringObject(brand.name + " brand mark")
    writer.add_metadata({"/Author": brand.name, "/Producer": brand.name, "/Creator": brand.name,
                         "/Subject": "Audit of " + run["url"]})
    writer.compress_identical_objects()
    target = assets / "agency-sample-2026-12-16.pdf"
    writer.write(target)
    saved = PdfReader(target, strict=True)
    assert len(saved.pages) == len(original.pages)
    assert footer in " ".join(saved.pages[0].extract_text().split())
    for a, b in zip(original.pages[1:], saved.pages[1:]):
        assert a.get_contents().get_data() == b.get_contents().get_data()


if __name__ == "__main__":
    build()
