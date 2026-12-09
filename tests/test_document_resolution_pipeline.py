"""Comprehensive tests for DocumentResolutionService covering all 10 required scenarios."""

from __future__ import annotations

import io
import uuid
import pytest
import pymupdf
from PIL import Image, ImageDraw

from backend.services.document_resolution import DocumentResolutionService
from backend.web_research.security import SecurityError, validate_url


def _make_native_pdf(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for txt in pages:
        page = doc.new_page()
        page.insert_text((72, 72), txt, fontsize=11)
    buf = doc.tobytes()
    doc.close()
    return buf


def _make_scanned_pdf(text_lines: list[str]) -> bytes:
    img = Image.new("RGB", (1200, 400), color="white")
    draw = ImageDraw.Draw(img)
    y = 40
    for line in text_lines:
        draw.text((40, y), line, fill="black")
        y += 40
    png_buf = io.BytesIO()
    img.save(png_buf, format="PNG")

    doc = pymupdf.open()
    page = doc.new_page(width=600, height=200)
    page.insert_image(page.rect, stream=png_buf.getvalue())
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def test_1_and_6_native_english_pdf_extraction():
    pdf_bytes = _make_native_pdf([
        "IN THE SUPREME COURT OF INDIA\nCriminal Appeal No. 1277 of 2014\nArnesh Kumar vs State of Bihar\n(2014) 8 SCC 273\nCORAM: Hon'ble Mr. Justice Chandramauli Kr. Prasad\nJudgment dated 2 July 2014.\nSection 41A CrPC notice is mandatory before arrest.",
        "Page 2: Police officers shall record reasons in writing under Section 41(1)(b)(ii) CrPC.",
    ])
    svc = DocumentResolutionService()
    extracted = svc.extract_pdf_text(pdf_bytes)
    assert extracted["page_count"] == 2
    assert extracted["ocr_used"] is False
    assert extracted["court"] == "Supreme Court of India"
    assert "(2014) 8 SCC 273" in (extracted["citation"] or "")
    assert "Section 41A CrPC" in extracted["pages_text"][0]["text"]
    assert "Page 2:" in extracted["pages_text"][1]["text"]


def test_4_scanned_pdf_triggers_ocr():
    pdf_bytes = _make_scanned_pdf([
        "SUPREME COURT OF INDIA",
        "WRIT PETITION NO 135 OF 1970",
        "BASIC STRUCTURE DOCTRINE",
    ])
    svc = DocumentResolutionService()
    extracted = svc.extract_pdf_text(pdf_bytes, language="eng")
    assert extracted["page_count"] == 1
    assert extracted["ocr_used"] is True
    assert "SUPREME COURT" in extracted["full_text"].upper()


def test_5_hindi_legal_document_extraction():
    from pathlib import Path
    from PIL import ImageFont

    font_path = next(
        (p for p in (r"C:\Windows\Fonts\Nirmala.ttc", r"C:\Windows\Fonts\mangal.ttf") if Path(p).exists()),
        None,
    )
    img = Image.new("RGB", (1400, 300), color="white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(font_path, 36) if font_path else None
    draw.text((40, 60), "भारत का उच्चतम न्यायालय - अनुच्छेद 21", fill="black", font=font)
    png_buf = io.BytesIO()
    img.save(png_buf, format="PNG")

    doc = pymupdf.open()
    page = doc.new_page(width=700, height=200)
    page.insert_image(page.rect, stream=png_buf.getvalue())
    pdf_bytes = doc.tobytes()
    doc.close()

    svc = DocumentResolutionService()
    extracted = svc.extract_pdf_text(pdf_bytes, language="eng+hin")
    assert extracted["page_count"] == 1
    assert extracted["language"] in {"hi", "mixed"}
    assert "भारत" in extracted["full_text"] or "न्यायालय" in extracted["full_text"] or "अनुच्छेद" in extracted["full_text"]


def test_2_and_3_html_judgment_and_indirect_pdf_discovery():
    html = """
    <html>
      <head><title>Kesavananda Bharati v. State of Kerala</title></head>
      <body>
        <header><a href="/circulars/1.pdf">Circular</a></header>
        <main>
          <h1>His Holiness Kesavananda Bharati v. State of Kerala</h1>
          <p>Supreme Court of India · Writ Petition (Civil) 135 of 1970 · 24 April 1973</p>
          <a href="https://cdnbbsr.s3waas.gov.in/s3ec0490f1f4972d133619a60c30f3559e/documents/aor_notice_circular/judgment_1973.pdf">View Judgment PDF</a>
        </main>
      </body>
    </html>
    """
    svc = DocumentResolutionService()
    links = svc.discover_pdf_links(html, "https://www.sci.gov.in/document/kb/")
    assert len(links) >= 1
    assert "judgment_1973.pdf" in links[0]

    parsed = svc.extract_html_content(html.encode("utf-8"), "https://www.sci.gov.in/document/kb/")
    assert parsed["court"] == "Supreme Court of India"
    assert "Kesavananda Bharati" in parsed["full_text"]


def test_7_and_8_ssrf_and_blocked_and_unavailable():
    with pytest.raises(SecurityError):
        validate_url("http://127.0.0.1/admin", require_https=False)
    with pytest.raises(SecurityError):
        validate_url("http://169.254.169.254/latest/meta-data/", require_https=False)

    svc = DocumentResolutionService()
    # Unavailable empty document cannot be marked VERIFIED even on .gov.in
    from backend.services.document_resolution import ResolvedDocument
    empty_gov = ResolvedDocument(
        doc_id="doc_test_empty",
        title="Empty Gov Page",
        original_url="https://www.sci.gov.in/empty",
        resolved_document_url="https://www.sci.gov.in/empty",
        full_text="",
    )
    verified = svc.verify_document_metadata(empty_gov)
    assert verified.retrieval_status == "UNAVAILABLE"
    assert verified.source_classification == "UNVERIFIED"


def test_9_invalid_pdf_rejected():
    svc = DocumentResolutionService()
    with pytest.raises(ValueError, match="Invalid PDF"):
        svc.extract_pdf_text(b"<html><body>Not a PDF</body></html>")


def test_10_secondary_source_never_marked_official():
    svc = DocumentResolutionService()
    from backend.services.document_resolution import ResolvedDocument
    ik_doc = ResolvedDocument(
        doc_id="doc_ik",
        title="Arnesh Kumar vs State Of Bihar",
        original_url="https://indiankanoon.org/doc/2982624/",
        resolved_document_url="https://indiankanoon.org/doc/2982624/",
        mime_type="text/html",
        page_count=4,
        full_text="Supreme Court of India judgment text " * 40,
    )
    checked = svc.verify_document_metadata(ik_doc)
    assert checked.source_classification == "SECONDARY_SOURCE"
    assert checked.retrieval_status == "VERIFIED"
    assert "Secondary source" in checked.availability_message


def test_11_html_extraction_strips_markup_scripts_and_styles():
    html = """
    <html>
      <head>
        <style>body { color: red; }</style>
        <script>console.log("secret-js");</script>
      </head>
      <body>
        <nav>Home | Judgments | Login</nav>
        <main>
          <h1>Dashrath Rupsingh Rathod v. State of Maharashtra</h1>
          <p>CRIMINAL APPEAL NO. 2287 OF 2009</p>
          <p>Section 138 of the Negotiable Instruments Act requires dishonour notice.</p>
        </main>
        <footer>Copyright notice</footer>
      </body>
    </html>
    """
    parsed = DocumentResolutionService().extract_html_content(html.encode("utf-8"), "https://indiankanoon.org/doc/123/")
    text = parsed["full_text"]
    assert "Dashrath Rupsingh Rathod" in text
    assert "Section 138 of the Negotiable Instruments Act" in text
    for forbidden in ("<html>", "<script>", "<style>", "secret-js", "color: red"):
        assert forbidden not in text


@pytest.mark.asyncio
async def test_12_ecourts_case_resolution_pdf_and_markdown_unpacking():
    pdf_bytes = _make_native_pdf([
        "IN THE COURT OF METROPOLITAN MAGISTRATE\nCNR NO: DLST020072612021\nOrder dated 15.05.2024: Summons issued under Section 138 NI Act."
    ])

    class _FakeECourtsClient:
        class config:
            is_available = True

        async def get_case(self, cnr: str):
            return {
                "data": {
                    "courtCaseData": {
                        "cnr": cnr,
                        "caseNumber": "CC/7261/2021",
                        "courtName": "Saket District Court",
                        "petitioners": ["ABC Finance Ltd"],
                        "respondents": ["Ramesh Kumar"],
                        "judges": ["MM-03 South"],
                        "actsAndSections": ["NI Act s.138"],
                        "judgmentOrders": [{"orderDate": "2024-05-15", "orderUrl": "order-1.pdf"}],
                    },
                    "files": {"files": [{"markdownContent": "Fallback markdown order text"}]},
                }
            }

        def normalize_case(self, case_data):
            from types import SimpleNamespace
            return SimpleNamespace(
                petitioners=case_data["petitioners"],
                respondents=case_data["respondents"],
                registration_number=case_data["caseNumber"],
                filing_number=None,
                court_name=case_data["courtName"],
                decision_date="2024-05-15",
                filing_date=None,
                judges=case_data["judges"],
                acts_and_sections=case_data["actsAndSections"],
            )

        async def get_order_pdf(self, cnr: str, filename: str):
            assert filename == "order-1.pdf"
            return pdf_bytes, "application/pdf"

    svc = DocumentResolutionService()
    resolved = await svc.resolve_ecourts_case(_FakeECourtsClient(), "DLST020072612021")
    assert resolved.retrieval_status == "VERIFIED"
    assert resolved.mime_type == "application/pdf"
    assert "Summons issued under Section 138 NI Act" in resolved.full_text

    from backend.api.library_content import _unpack_ecourts_markdown
    md, has_orders = _unpack_ecourts_markdown((await _FakeECourtsClient().get_case("DLST020072612021"))["data"])
    assert "Fallback markdown order text" in md
    assert has_orders is True
