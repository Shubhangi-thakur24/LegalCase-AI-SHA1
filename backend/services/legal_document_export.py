"""Structured DOCX, PDF, HTML, and TXT export for Legal Editor documents."""

from __future__ import annotations

import base64
import io
import logging
import re
from html import escape, unescape
from typing import Any

import pymupdf
from docx import Document as DocxDocument
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt, RGBColor
from PIL import Image

from backend.knowledge_graph.nlp.citation_extractor import CitationExtractor
from backend.services.legal_document_sanitizer import sanitize_rich_html

logger = logging.getLogger(__name__)

_DATA_IMAGE_RE = re.compile(r"^data:image/(png|jpeg|jpg|webp);base64,([A-Za-z0-9+/=\s]+)$", re.IGNORECASE)
_HEX_COLOR_RE = re.compile(r"^#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")
_TAG_STRIP_RE = re.compile(r"<[^>]+>")


def _strip_html(html: str | None) -> str:
    if not html:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", html, flags=re.IGNORECASE)
    text = re.sub(r"</(p|div|li|h[1-6])>", "\n", text, flags=re.IGNORECASE)
    text = _TAG_STRIP_RE.sub("", text)
    return unescape(text).strip()


def _parse_hex_rgb(color: str | None) -> tuple[int, int, int] | None:
    if not color:
        return None
    m = _HEX_COLOR_RE.match(color.strip())
    if not m:
        return None
    hex_str = m.group(1)
    if len(hex_str) == 3:
        hex_str = "".join(c * 2 for c in hex_str)
    return int(hex_str[0:2], 16), int(hex_str[2:4], 16), int(hex_str[4:6], 16)


def _decode_safe_image(data_url: str | None) -> tuple[io.BytesIO, int, int] | None:
    if not data_url:
        return None
    match = _DATA_IMAGE_RE.match(data_url.strip())
    if not match:
        return None
    try:
        raw = base64.b64decode(match.group(2), validate=True)
        if len(raw) > 8 * 1024 * 1024:
            return None
        with Image.open(io.BytesIO(raw)) as img:
            img.load()
            w, h = img.size
            out = io.BytesIO()
            fmt = "PNG" if img.mode in ("RGBA", "LA", "P") else "JPEG"
            if fmt == "JPEG" and img.mode != "RGB":
                img = img.convert("RGB")
            img.save(out, format=fmt)
            out.seek(0)
            return out, w, h
    except Exception:
        return None


def _format_page_number(num: int, fmt: str) -> str:
    if num < 1:
        num = 1
    if fmt in {"roman_lower", "roman_upper"}:
        val = [1000, 900, 500, 400, 100, 90, 50, 40, 10, 9, 5, 4, 1]
        syms = ["M", "CM", "D", "CD", "C", "XC", "L", "XL", "X", "IX", "V", "IV", "I"]
        roman = []
        n = num
        for i, v in enumerate(val):
            while n >= v:
                roman.append(syms[i])
                n -= v
        res = "".join(roman)
        return res.lower() if fmt == "roman_lower" else res
    return str(num)


def _resolve_dimensions_mm(page_settings: dict[str, Any]) -> tuple[float, float, dict[str, float]]:
    presets = {
        "A4": (210.0, 297.0),
        "Letter": (215.9, 279.4),
        "Legal": (215.9, 355.6),
    }
    size = str(page_settings.get("size") or "A4")
    w, h = presets.get(size, (float(page_settings.get("widthMm") or 210), float(page_settings.get("heightMm") or 297)))
    orientation = str(page_settings.get("orientation") or "portrait")
    if orientation == "landscape" and w < h:
        w, h = h, w
    elif orientation == "portrait" and w > h:
        w, h = h, w
    margins = page_settings.get("marginsMm") or {}
    return w, h, {
        "top": float(margins.get("top", 25.4)),
        "bottom": float(margins.get("bottom", 25.4)),
        "left": float(margins.get("left", 25.4)),
        "right": float(margins.get("right", 25.4)),
    }


def _collect_notes(editor_json: dict[str, Any] | None) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    footnotes: list[dict[str, str]] = []
    endnotes: list[dict[str, str]] = []

    def walk(node: Any) -> None:
        if not isinstance(node, dict):
            return
        if node.get("type") == "footnote":
            attrs = node.get("attrs") or {}
            kind = str(attrs.get("noteKind") or "footnote")
            text = str(attrs.get("content") or "").strip()
            item = {"id": str(attrs.get("noteId") or len(footnotes) + len(endnotes) + 1), "content": text}
            if kind == "endnote":
                endnotes.append(item)
            else:
                footnotes.append(item)
        for child in node.get("content") or []:
            walk(child)

    if editor_json:
        walk(editor_json)
    return footnotes, endnotes


# ---------------------------------------------------------------------------
# DOCX Export
# ---------------------------------------------------------------------------


def _docx_align(value: str | None) -> WD_ALIGN_PARAGRAPH:
    mapping = {
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
        "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
    }
    return mapping.get(str(value or "left").lower(), WD_ALIGN_PARAGRAPH.LEFT)


def _add_page_number_field(paragraph, fmt: str = "decimal") -> None:
    run = paragraph.add_run()
    instr = "PAGE"
    if fmt == "roman_lower":
        instr = "PAGE \\* roman"
    elif fmt == "roman_upper":
        instr = "PAGE \\* ROMAN"
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = f" {instr} "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr_text)
    run._r.append(fld_sep)
    run._r.append(fld_end)


def _set_cell_shading(cell, hex_color: str) -> None:
    rgb = _parse_hex_rgb(hex_color)
    if not rgb:
        return
    hex_val = f"{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_val}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, pad_pt: float) -> None:
    dxa = int(pad_pt * 20)
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for side in ("top", "bottom", "left", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(dxa))
        el.set(qn("w:type"), "dxa")
        tc_mar.append(el)
    tc_pr.append(tc_mar)


def _populate_header_footer_part(part, texts: list[str], align: str, logo_data_url: str | None = None, add_page_num: bool = False, page_num_fmt: str = "decimal") -> None:
    p = part.paragraphs[0] if part.paragraphs else part.add_paragraph()
    p.alignment = _docx_align(align)
    if logo_data_url:
        decoded = _decode_safe_image(logo_data_url)
        if decoded:
            img_io, _, _ = decoded
            p.add_run().add_picture(img_io, height=Inches(0.35))
            p.add_run("  ")
    joined = " · ".join(t for t in texts if t)
    if joined:
        r = p.add_run(joined)
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0x57, 0x53, 0x4E)
    if add_page_num:
        if joined:
            p.add_run("   |   Page ")
        else:
            r_lbl = p.add_run("Page ")
            r_lbl.font.size = Pt(9)
            r_lbl.font.color.rgb = RGBColor(0x57, 0x53, 0x4E)
        _add_page_number_field(p, page_num_fmt)


def export_to_docx(
    *,
    title: str,
    content: str,
    editor_json: dict[str, Any] | None,
    page_settings: dict[str, Any],
    header_config: dict[str, Any],
    footer_config: dict[str, Any],
    include_authorities_index: bool = False,
) -> tuple[bytes, list[str]]:
    warnings: list[str] = []
    doc = DocxDocument()

    w_mm, h_mm, margins = _resolve_dimensions_mm(page_settings)
    section = doc.sections[0]
    section.page_width = Mm(w_mm)
    section.page_height = Mm(h_mm)
    section.orientation = WD_ORIENT.LANDSCAPE if w_mm > h_mm else WD_ORIENT.PORTRAIT
    section.top_margin = Mm(margins["top"])
    section.bottom_margin = Mm(margins["bottom"])
    section.left_margin = Mm(margins["left"])
    section.right_margin = Mm(margins["right"])

    content_width_in = max(1.5, (w_mm - margins["left"] - margins["right"]) / 25.4)

    # Configure page number start in section properties
    start_num = int(footer_config.get("startNumber") or 1)
    pg_num_type = OxmlElement("w:pgNumType")
    pg_num_type.set(qn("w:start"), str(start_num))
    fmt_map = {"decimal": "decimal", "roman_lower": "lowerRoman", "roman_upper": "upperRoman"}
    pg_num_fmt = str(footer_config.get("pageNumberFormat") or "decimal")
    pg_num_type.set(qn("w:fmt"), fmt_map.get(pg_num_fmt, "decimal"))
    section._sectPr.append(pg_num_type)

    different_first = bool(header_config.get("differentFirstPage") or footer_config.get("differentFirstPage") or footer_config.get("hideFirstPageNumber"))
    different_odd_even = bool(header_config.get("differentOddEven") or footer_config.get("differentOddEven"))
    section.different_first_page_header_footer = different_first
    doc.settings.odd_and_even_pages_header_footer = different_odd_even

    show_pg = bool(footer_config.get("showPageNumber", True))
    pg_pos = str(footer_config.get("pageNumberPosition") or "bottom")
    pg_align = str(footer_config.get("pageNumberAlign") or footer_config.get("align") or "right")
    hide_first_num = bool(footer_config.get("hideFirstPageNumber", False))

    if header_config.get("enabled") or (show_pg and pg_pos == "top"):
        header_texts = [
            str(header_config.get("courtOrOrgName") or "").strip(),
            str(header_config.get("documentTitleText") or "").strip(),
            _strip_html(header_config.get("contentHtml")),
        ]
        _populate_header_footer_part(
            section.header,
            header_texts,
            str(header_config.get("align") or pg_align),
            header_config.get("logoDataUrl"),
            add_page_num=(show_pg and pg_pos == "top"),
            page_num_fmt=pg_num_fmt,
        )
        if different_first:
            first_texts = [_strip_html(header_config.get("firstPageHtml")) or ("" if header_config.get("differentFirstPage") else " · ".join(t for t in header_texts if t))]
            _populate_header_footer_part(
                section.first_page_header,
                first_texts,
                str(header_config.get("align") or pg_align),
                header_config.get("logoDataUrl") if not header_config.get("differentFirstPage") else None,
                add_page_num=(show_pg and pg_pos == "top" and not hide_first_num),
                page_num_fmt=pg_num_fmt,
            )
        if different_odd_even:
            even_texts = [_strip_html(header_config.get("evenPageHtml")) or " · ".join(t for t in header_texts if t)]
            _populate_header_footer_part(
                section.even_page_header,
                even_texts,
                str(header_config.get("align") or pg_align),
                add_page_num=(show_pg and pg_pos == "top"),
                page_num_fmt=pg_num_fmt,
            )

    if footer_config.get("enabled", True) or (show_pg and pg_pos == "bottom"):
        footer_texts = [
            str(footer_config.get("documentReference") or "").strip(),
            str(footer_config.get("dateText") or "").strip(),
            _strip_html(footer_config.get("contentHtml")),
        ]
        _populate_header_footer_part(
            section.footer,
            footer_texts,
            str(footer_config.get("align") or pg_align),
            add_page_num=(show_pg and pg_pos == "bottom"),
            page_num_fmt=pg_num_fmt,
        )
        if different_first:
            first_f_texts = [_strip_html(footer_config.get("firstPageHtml")) or ("" if footer_config.get("differentFirstPage") else " · ".join(t for t in footer_texts if t))]
            _populate_header_footer_part(
                section.first_page_footer,
                first_f_texts,
                str(footer_config.get("align") or pg_align),
                add_page_num=(show_pg and pg_pos == "bottom" and not hide_first_num),
                page_num_fmt=pg_num_fmt,
            )
        if different_odd_even:
            even_f_texts = [_strip_html(footer_config.get("evenPageHtml")) or " · ".join(t for t in footer_texts if t)]
            _populate_header_footer_part(
                section.even_page_footer,
                even_f_texts,
                str(footer_config.get("align") or pg_align),
                add_page_num=(show_pg and pg_pos == "bottom"),
                page_num_fmt=pg_num_fmt,
            )

    if (page_settings.get("border") or {}).get("enabled"):
        warnings.append("Page border styling is simplified in DOCX export; PDF export preserves exact page borders.")
    if page_settings.get("background") and str(page_settings.get("background")).lower() not in {"#ffffff", "#fff", "white"}:
        warnings.append("Custom page background tint is preserved in PDF/HTML export; Word keeps clean white print paper by default.")

    footnotes, endnotes = _collect_notes(editor_json)
    note_counter = {"fn": 0, "en": 0}

    def add_inline_nodes(paragraph, nodes: list[dict[str, Any]]) -> None:
        for item in nodes:
            ntype = item.get("type")
            if ntype == "hardBreak":
                paragraph.add_run().add_break()
                continue
            if ntype == "footnote":
                attrs = item.get("attrs") or {}
                kind = str(attrs.get("noteKind") or "footnote")
                if kind == "endnote":
                    note_counter["en"] += 1
                    label = f"[E{note_counter['en']}]"
                else:
                    note_counter["fn"] += 1
                    label = f"[{note_counter['fn']}]"
                r = paragraph.add_run(label)
                r.font.superscript = True
                r.font.size = Pt(9)
                continue
            if ntype != "text":
                continue

            text_val = str(item.get("text") or "")
            run = paragraph.add_run(text_val)
            for mark in item.get("marks") or []:
                mtype = mark.get("type")
                attrs = mark.get("attrs") or {}
                if mtype == "bold":
                    run.bold = True
                elif mtype == "italic":
                    run.italic = True
                elif mtype == "underline":
                    run.underline = True
                elif mtype == "strike":
                    run.font.strike = True
                elif mtype == "superscript":
                    run.font.superscript = True
                elif mtype == "subscript":
                    run.font.subscript = True
                elif mtype == "link":
                    run.underline = True
                    run.font.color.rgb = RGBColor(0x1D, 0x4E, 0xD8)
                elif mtype == "highlight":
                    from docx.enum.text import WD_COLOR_INDEX
                    run.font.highlight_color = WD_COLOR_INDEX.YELLOW
                elif mtype == "textStyle":
                    if attrs.get("fontFamily"):
                        run.font.name = str(attrs["fontFamily"]).split(",")[0].strip(" \"'")
                    if attrs.get("fontSize"):
                        m_sz = re.search(r"(\d+(?:\.\d+)?)", str(attrs["fontSize"]))
                        if m_sz:
                            run.font.size = Pt(float(m_sz.group(1)))
                    if attrs.get("color"):
                        rgb = _parse_hex_rgb(str(attrs["color"]))
                        if rgb:
                            run.font.color.rgb = RGBColor(*rgb)

    def apply_paragraph_attrs(p, attrs: dict[str, Any]) -> None:
        pf = p.paragraph_format
        if attrs.get("textAlign"):
            p.alignment = _docx_align(attrs["textAlign"])
        if attrs.get("lineHeight"):
            try:
                pf.line_spacing = float(attrs["lineHeight"])
            except (TypeError, ValueError):
                pass
        if attrs.get("spaceBefore") is not None:
            pf.space_before = Pt(float(attrs["spaceBefore"]))
        if attrs.get("spaceAfter") is not None:
            pf.space_after = Pt(float(attrs["spaceAfter"]))
        indent_lvl = int(attrs.get("indentLevel") or 0)
        left_pt = indent_lvl * 24.0
        hanging = float(attrs.get("hangingIndent") or 0)
        first_line = float(attrs.get("firstLineIndent") or 0)
        if hanging > 0:
            pf.left_indent = Pt(left_pt + hanging)
            pf.first_line_indent = Pt(-hanging)
        else:
            if left_pt > 0:
                pf.left_indent = Pt(left_pt)
            if first_line > 0:
                pf.first_line_indent = Pt(first_line)
        if attrs.get("keepWithNext"):
            pf.keep_with_next = True
        if attrs.get("pageBreakBefore"):
            pf.page_break_before = True

    def render_blocks(container, blocks: list[dict[str, Any]], list_prefix: str = "") -> None:
        for block in blocks:
            btype = block.get("type")
            attrs = block.get("attrs") or {}
            children = block.get("content") or []

            if btype == "pageBreak":
                doc.add_page_break()
            elif btype == "horizontalRule":
                p = container.add_paragraph()
                p_pr = p._p.get_or_add_pPr()
                p_bdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="1" w:color="94A3B8"/></w:pBdr>')
                p_pr.append(p_bdr)
            elif btype in {"paragraph", "heading"}:
                if btype == "heading":
                    level = max(1, min(4, int(attrs.get("level") or 1)))
                    p = container.add_heading(level=level)
                else:
                    p = container.add_paragraph()
                apply_paragraph_attrs(p, attrs)
                if list_prefix:
                    p.add_run(list_prefix)
                    list_prefix = ""
                add_inline_nodes(p, children)
            elif btype == "blockquote":
                for sub in children:
                    if sub.get("type") == "paragraph":
                        p = container.add_paragraph()
                        apply_paragraph_attrs(p, sub.get("attrs") or {})
                        p.paragraph_format.left_indent = Inches(0.45)
                        p.paragraph_format.right_indent = Inches(0.25)
                        add_inline_nodes(p, sub.get("content") or [])
            elif btype in {"bulletList", "orderedList"}:
                style_kind = str(attrs.get("listStyleType") or "decimal")
                start = int(attrs.get("start") or 1)
                for idx, li in enumerate(children):
                    num = start + idx
                    if btype == "bulletList":
                        prefix = "•  "
                    elif style_kind == "lower-alpha":
                        prefix = f"({chr(96 + ((num - 1) % 26) + 1)}) "
                    elif style_kind == "upper-alpha":
                        prefix = f"{chr(64 + ((num - 1) % 26) + 1)}. "
                    elif style_kind == "lower-roman":
                        prefix = f"{_format_page_number(num, 'roman_lower')}. "
                    elif style_kind == "upper-roman":
                        prefix = f"{_format_page_number(num, 'roman_upper')}. "
                    elif style_kind == "legal-clause":
                        prefix = f"Clause {num}. "
                    else:
                        prefix = f"{num}. "
                    li_children = li.get("content") or []
                    for sub_idx, sub in enumerate(li_children):
                        if sub.get("type") == "paragraph":
                            p = container.add_paragraph()
                            apply_paragraph_attrs(p, sub.get("attrs") or {})
                            p.paragraph_format.left_indent = Inches(0.35)
                            p.paragraph_format.first_line_indent = Inches(-0.2)
                            if sub_idx == 0:
                                p.add_run(prefix)
                            add_inline_nodes(p, sub.get("content") or [])
                        elif sub.get("type") in {"bulletList", "orderedList"}:
                            render_blocks(container, [sub])
            elif btype in {"legalTextBox", "legalSignatureBlock"}:
                p = container.add_paragraph()
                p_pr = p._p.get_or_add_pPr()
                p_bdr = parse_xml(
                    f'<w:pBdr {nsdecls("w")}>'
                    '<w:top w:val="single" w:sz="4" w:space="4" w:color="CBD5E1"/>'
                    '<w:left w:val="single" w:sz="8" w:space="6" w:color="70502B"/>'
                    '<w:bottom w:val="single" w:sz="4" w:space="4" w:color="CBD5E1"/>'
                    '<w:right w:val="single" w:sz="4" w:space="4" w:color="CBD5E1"/>'
                    "</w:pBdr>"
                )
                p_pr.append(p_bdr)
                if children:
                    for sub_idx, sub in enumerate(children):
                        if sub.get("type") == "paragraph":
                            target_p = p if sub_idx == 0 else container.add_paragraph()
                            add_inline_nodes(target_p, sub.get("content") or [])
                        elif sub.get("type") == "image":
                            decoded = _decode_safe_image((sub.get("attrs") or {}).get("src"))
                            if decoded:
                                img_io, _, _ = decoded
                                container.add_paragraph().add_run().add_picture(img_io, width=Inches(min(2.4, content_width_in)))
                else:
                    p.add_run(str(attrs.get("label") or "Authorized Signatory"))
            elif btype == "image":
                decoded = _decode_safe_image(attrs.get("src"))
                if decoded:
                    img_io, _, _ = decoded
                    p = container.add_paragraph()
                    p.alignment = _docx_align(attrs.get("align") or "left")
                    width_pct_raw = str(attrs.get("width") or "60%").replace("%", "")
                    try:
                        pct = max(10.0, min(100.0, float(width_pct_raw)))
                    except ValueError:
                        pct = 60.0
                    p.add_run().add_picture(img_io, width=Inches(content_width_in * (pct / 100.0)))
            elif btype == "table":
                rows_data = [r for r in children if r.get("type") == "tableRow"]
                if not rows_data:
                    continue
                col_count = max(
                    sum(int((c.get("attrs") or {}).get("colspan") or 1) for c in (r.get("content") or []))
                    for r in rows_data
                )
                if col_count <= 0:
                    continue
                tbl = doc.add_table(rows=len(rows_data), cols=col_count)
                tbl.style = "Table Grid"
                tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                occupied: set[tuple[int, int]] = set()

                for r_idx, row_node in enumerate(rows_data):
                    c_idx = 0
                    is_header_row = False
                    for cell_node in row_node.get("content") or []:
                        while (r_idx, c_idx) in occupied and c_idx < col_count:
                            c_idx += 1
                        if c_idx >= col_count:
                            break
                        cattrs = cell_node.get("attrs") or {}
                        colspan = max(1, int(cattrs.get("colspan") or 1))
                        rowspan = max(1, int(cattrs.get("rowspan") or 1))
                        if cell_node.get("type") == "tableHeader":
                            is_header_row = True

                        target_cell = tbl.cell(r_idx, c_idx)
                        end_r = min(len(rows_data) - 1, r_idx + rowspan - 1)
                        end_c = min(col_count - 1, c_idx + colspan - 1)
                        if end_r > r_idx or end_c > c_idx:
                            target_cell.merge(tbl.cell(end_r, end_c))

                        for rr in range(r_idx, end_r + 1):
                            for cc in range(c_idx, end_c + 1):
                                occupied.add((rr, cc))

                        bg = cattrs.get("backgroundColor")
                        if bg:
                            _set_cell_shading(target_cell, str(bg))
                        elif is_header_row:
                            _set_cell_shading(target_cell, "#f1f5f9")
                        pad = float(cattrs.get("cellPadding") or 6)
                        _set_cell_margins(target_cell, pad)
                        target_cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP

                        target_cell.text = ""
                        cell_blocks = cell_node.get("content") or []
                        for cb_idx, cb in enumerate(cell_blocks):
                            cp = target_cell.paragraphs[0] if cb_idx == 0 else target_cell.add_paragraph()
                            cb_attrs = dict(cb.get("attrs") or {})
                            if cattrs.get("textAlign") and not cb_attrs.get("textAlign"):
                                cb_attrs["textAlign"] = cattrs["textAlign"]
                            apply_paragraph_attrs(cp, cb_attrs)
                            add_inline_nodes(cp, cb.get("content") or [])
                            if is_header_row:
                                for run in cp.runs:
                                    run.bold = True

                        c_idx += colspan

                    if is_header_row:
                        tr_pr = tbl.rows[r_idx]._tr.get_or_add_trPr()
                        tr_pr.append(OxmlElement("w:tblHeader"))

    if editor_json and isinstance(editor_json.get("content"), list):
        render_blocks(doc, editor_json["content"])
    elif content:
        for para in content.split("\n"):
            doc.add_paragraph(para)

    if footnotes:
        doc.add_paragraph().add_run("Footnotes").bold = True
        for i, fn in enumerate(footnotes, start=1):
            p = doc.add_paragraph()
            r = p.add_run(f"[{i}] {fn['content']}")
            r.font.size = Pt(9.5)

    if endnotes:
        doc.add_paragraph().add_run("Endnotes").bold = True
        for i, en in enumerate(endnotes, start=1):
            p = doc.add_paragraph()
            r = p.add_run(f"[E{i}] {en['content']}")
            r.font.size = Pt(9.5)

    if include_authorities_index and content.strip():
        citations = CitationExtractor().extract_unique(content)
        if citations:
            doc.add_paragraph().add_run("AUTHORITIES INDEX").bold = True
            for cit in citations:
                doc.add_paragraph(f"• {cit.canonical_citation}")

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue(), warnings


# ---------------------------------------------------------------------------
# PDF Export (PyMuPDF Story + Header/Footer/Page Number Vector Layer)
# ---------------------------------------------------------------------------


def _editor_json_to_html(
    editor_json: dict[str, Any] | None,
    fallback_content: str,
    include_authorities_index: bool,
) -> str:
    footnotes, endnotes = _collect_notes(editor_json)
    note_counter = {"fn": 0, "en": 0}

    def render_inline(nodes: list[dict[str, Any]]) -> str:
        parts: list[str] = []
        for item in nodes:
            ntype = item.get("type")
            if ntype == "hardBreak":
                parts.append("<br/>")
                continue
            if ntype == "footnote":
                attrs = item.get("attrs") or {}
                kind = str(attrs.get("noteKind") or "footnote")
                if kind == "endnote":
                    note_counter["en"] += 1
                    parts.append(f"<sup>[E{note_counter['en']}]</sup>")
                else:
                    note_counter["fn"] += 1
                    parts.append(f"<sup>[{note_counter['fn']}]</sup>")
                continue
            if ntype != "text":
                continue

            txt = escape(str(item.get("text") or ""))
            for mark in item.get("marks") or []:
                mtype = mark.get("type")
                attrs = mark.get("attrs") or {}
                if mtype == "bold":
                    txt = f"<b>{txt}</b>"
                elif mtype == "italic":
                    txt = f"<i>{txt}</i>"
                elif mtype == "underline":
                    txt = f"<u>{txt}</u>"
                elif mtype == "strike":
                    txt = f"<s>{txt}</s>"
                elif mtype == "superscript":
                    txt = f"<sup>{txt}</sup>"
                elif mtype == "subscript":
                    txt = f"<sub>{txt}</sub>"
                elif mtype == "highlight":
                    bg = escape(str(attrs.get("color") or "#fef08a"), quote=True)
                    txt = f'<span style="background-color:{bg};">{txt}</span>'
                elif mtype == "link":
                    href = str(attrs.get("href") or "")
                    if re.match(r"^(https?://|mailto:|#)", href, re.IGNORECASE):
                        txt = f'<a href="{escape(href, quote=True)}" style="color:#1d4ed8;text-decoration:underline;">{txt}</a>'
                elif mtype == "textStyle":
                    styles: list[str] = []
                    if attrs.get("fontFamily"):
                        styles.append(f"font-family:{escape(str(attrs['fontFamily']), quote=True)}")
                    if attrs.get("fontSize"):
                        styles.append(f"font-size:{escape(str(attrs['fontSize']), quote=True)}")
                    if attrs.get("color"):
                        styles.append(f"color:{escape(str(attrs['color']), quote=True)}")
                    if styles:
                        txt = f'<span style="{";".join(styles)}">{txt}</span>'
            parts.append(txt)
        return "".join(parts)

    def block_style(attrs: dict[str, Any]) -> str:
        s: list[str] = []
        if attrs.get("textAlign"):
            s.append(f"text-align:{attrs['textAlign']}")
        if attrs.get("lineHeight"):
            s.append(f"line-height:{attrs['lineHeight']}")
        if attrs.get("spaceBefore") is not None:
            s.append(f"margin-top:{float(attrs['spaceBefore'])}pt")
        if attrs.get("spaceAfter") is not None:
            s.append(f"margin-bottom:{float(attrs['spaceAfter'])}pt")
        indent_lvl = int(attrs.get("indentLevel") or 0)
        hanging = float(attrs.get("hangingIndent") or 0)
        first_line = float(attrs.get("firstLineIndent") or 0)
        if hanging > 0:
            s.append(f"margin-left:{indent_lvl * 24 + hanging}pt")
            s.append(f"text-indent:-{hanging}pt")
        else:
            if indent_lvl > 0:
                s.append(f"margin-left:{indent_lvl * 24}pt")
            if first_line > 0:
                s.append(f"text-indent:{first_line}pt")
        if attrs.get("keepWithNext"):
            s.append("page-break-after:avoid;break-after:avoid")
        if attrs.get("pageBreakBefore"):
            s.append("page-break-before:always;break-before:page")
        return ";".join(s)

    def render_blocks(blocks: list[dict[str, Any]]) -> str:
        out: list[str] = []
        for b in blocks:
            btype = b.get("type")
            attrs = b.get("attrs") or {}
            children = b.get("content") or []
            if btype == "pageBreak":
                out.append('<div style="page-break-before:always;break-before:page;"></div>')
            elif btype == "horizontalRule":
                out.append('<hr style="border:none;border-top:1px solid #94a3b8;margin:10pt 0;" />')
            elif btype == "paragraph":
                st = block_style(attrs)
                inner = render_inline(children) or "&nbsp;"
                out.append(f'<p style="{st}">{inner}</p>')
            elif btype == "heading":
                lvl = max(1, min(4, int(attrs.get("level") or 1)))
                st = block_style(attrs)
                out.append(f'<h{lvl} style="{st}">{render_inline(children)}</h{lvl}>')
            elif btype == "blockquote":
                out.append(f'<blockquote style="border-left:3pt solid #94a3b8;padding-left:12pt;margin:8pt 0 8pt 16pt;color:#334155;">{render_blocks(children)}</blockquote>')
            elif btype == "bulletList":
                out.append(f'<ul style="margin:6pt 0 6pt 18pt;">{render_blocks(children)}</ul>')
            elif btype == "orderedList":
                lstyle = str(attrs.get("listStyleType") or "decimal")
                css_lstyle = "decimal" if lstyle == "legal-clause" else lstyle
                start = int(attrs.get("start") or 1)
                out.append(f'<ol start="{start}" style="margin:6pt 0 6pt 20pt;list-style-type:{escape(css_lstyle, quote=True)};">{render_blocks(children)}</ol>')
            elif btype == "listItem":
                out.append(f"<li>{render_blocks(children)}</li>")
            elif btype in {"legalTextBox", "legalSignatureBlock"}:
                out.append(f'<div style="border:1pt solid #94a3b8;border-left:3pt solid #70502b;padding:8pt 12pt;margin:10pt 0;background:#fffdf8;">{render_blocks(children)}</div>')
            elif btype == "image":
                src = str(attrs.get("src") or "")
                if _DATA_IMAGE_RE.match(src) or src.startswith("https://"):
                    align = str(attrs.get("align") or "left")
                    width = escape(str(attrs.get("width") or "60%"), quote=True)
                    out.append(f'<div style="text-align:{align};margin:8pt 0;"><img src="{src}" style="width:{width};max-width:100%;height:auto;" /></div>')
            elif btype == "table":
                rows_html: list[str] = []
                for row in children:
                    if row.get("type") != "tableRow":
                        continue
                    cells_html: list[str] = []
                    for cell in row.get("content") or []:
                        cattrs = cell.get("attrs") or {}
                        tag = "th" if cell.get("type") == "tableHeader" else "td"
                        cs = int(cattrs.get("colspan") or 1)
                        rs = int(cattrs.get("rowspan") or 1)
                        bg = str(cattrs.get("backgroundColor") or ("#f1f5f9" if tag == "th" else "#ffffff"))
                        pad = float(cattrs.get("cellPadding") or 6)
                        align = str(cattrs.get("textAlign") or "left")
                        bcolor = str(cattrs.get("borderColor") or "#cbd5e1")
                        cells_html.append(
                            f'<{tag} colspan="{cs}" rowspan="{rs}" style="border:0.75pt solid {escape(bcolor, quote=True)};background-color:{escape(bg, quote=True)};padding:{pad}pt;text-align:{escape(align, quote=True)};vertical-align:top;">{render_blocks(cell.get("content") or [])}</{tag}>'
                        )
                    rows_html.append(f"<tr>{''.join(cells_html)}</tr>")
                out.append(f'<table style="width:100%;border-collapse:collapse;margin:8pt 0;">{"".join(rows_html)}</table>')
        return "".join(out)

    if editor_json and isinstance(editor_json.get("content"), list):
        body = render_blocks(editor_json["content"])
    else:
        body = "".join(f"<p>{escape(line) or '&nbsp;'}</p>" for line in (fallback_content or "").split("\n"))

    if footnotes:
        fn_items = "".join(f"<li>[{i}] {escape(fn['content'])}</li>" for i, fn in enumerate(footnotes, start=1))
        body += f'<hr style="border:none;border-top:0.75pt solid #cbd5e1;margin:14pt 0 6pt;"/><div style="font-size:9.5pt;"><b>Footnotes</b><ul style="list-style:none;padding-left:0;">{fn_items}</ul></div>'
    if endnotes:
        en_items = "".join(f"<li>[E{i}] {escape(en['content'])}</li>" for i, en in enumerate(endnotes, start=1))
        body += f'<div style="font-size:9.5pt;margin-top:10pt;"><b>Endnotes</b><ul style="list-style:none;padding-left:0;">{en_items}</ul></div>'
    if include_authorities_index and fallback_content.strip():
        citations = CitationExtractor().extract_unique(fallback_content)
        if citations:
            items = "".join(f"<li>• {escape(c.canonical_citation)}</li>" for c in citations)
            body += f'<div style="margin-top:14pt;"><h4>AUTHORITIES INDEX</h4><ul style="list-style:none;padding-left:0;">{items}</ul></div>'
    return body


def export_to_pdf(
    *,
    title: str,
    content: str,
    editor_json: dict[str, Any] | None,
    page_settings: dict[str, Any],
    header_config: dict[str, Any],
    footer_config: dict[str, Any],
    include_authorities_index: bool = False,
) -> tuple[bytes, list[str]]:
    warnings: list[str] = []
    w_mm, h_mm, margins = _resolve_dimensions_mm(page_settings)
    mm_to_pt = 72.0 / 25.4
    w_pt = w_mm * mm_to_pt
    h_pt = h_mm * mm_to_pt
    m_top = margins["top"] * mm_to_pt
    m_bottom = margins["bottom"] * mm_to_pt
    m_left = margins["left"] * mm_to_pt
    m_right = margins["right"] * mm_to_pt

    header_reserve = 26.0 if header_config.get("enabled") or (footer_config.get("showPageNumber", True) and footer_config.get("pageNumberPosition") == "top") else 0.0
    footer_reserve = 24.0 if footer_config.get("enabled", True) or (footer_config.get("showPageNumber", True) and footer_config.get("pageNumberPosition", "bottom") == "bottom") else 0.0

    body_html = _editor_json_to_html(editor_json, content, include_authorities_index)
    full_html = f"""
    <html>
      <head>
        <style>
          body {{ font-family: Georgia, "Times New Roman", "Nirmala UI", sans-serif; font-size: 11.5pt; line-height: 1.5; color: #1e293b; }}
          h1 {{ font-size: 17pt; margin: 10pt 0 6pt; }}
          h2 {{ font-size: 14pt; margin: 9pt 0 5pt; }}
          h3 {{ font-size: 12pt; margin: 7pt 0 4pt; }}
          p {{ margin: 0 0 6pt; }}
        </style>
      </head>
      <body>{body_html or "<p>&nbsp;</p>"}</body>
    </html>
    """

    buf = io.BytesIO()
    writer = pymupdf.DocumentWriter(buf)
    story = pymupdf.Story(full_html)
    mediabox = pymupdf.Rect(0, 0, w_pt, h_pt)
    content_rect = pymupdf.Rect(
        m_left,
        m_top + header_reserve,
        max(m_left + 40, w_pt - m_right),
        max(m_top + header_reserve + 40, h_pt - m_bottom - footer_reserve),
    )

    more = True
    pages_drawn = 0
    while more and pages_drawn < 500:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(content_rect)
        story.draw(dev, None)
        writer.end_page()
        pages_drawn += 1
    writer.close()

    pdf_doc = pymupdf.open("pdf", buf.getvalue())
    bg_rgb = _parse_hex_rgb(str(page_settings.get("background") or "#ffffff"))
    border_cfg = page_settings.get("border") or {}
    border_enabled = bool(border_cfg.get("enabled"))
    border_rgb = _parse_hex_rgb(str(border_cfg.get("color") or "#cbd5e1")) or (0xCB, 0xD5, 0xE1)
    border_w = float(border_cfg.get("widthPx") or 1)

    show_pg = bool(footer_config.get("showPageNumber", True))
    pg_pos = str(footer_config.get("pageNumberPosition") or "bottom")
    pg_align = str(footer_config.get("pageNumberAlign") or footer_config.get("align") or "right")
    pg_fmt = str(footer_config.get("pageNumberFormat") or "decimal")
    start_num = int(footer_config.get("startNumber") or 1)
    hide_first = bool(footer_config.get("hideFirstPageNumber", False))

    logo_decoded = _decode_safe_image(header_config.get("logoDataUrl"))
    logo_bytes = logo_decoded[0].getvalue() if logo_decoded else None

    align_map = {"left": 0, "center": 1, "right": 2}

    for idx, page in enumerate(pdf_doc):
        page_num = idx + start_num
        is_first = idx == 0
        is_even = (idx + 1) % 2 == 0

        if bg_rgb and bg_rgb != (255, 255, 255):
            shape = page.new_shape()
            shape.draw_rect(mediabox)
            shape.finish(fill=(bg_rgb[0] / 255, bg_rgb[1] / 255, bg_rgb[2] / 255), color=None, overlay=False)
            shape.commit(overlay=False)

        if border_enabled:
            b_rect = pymupdf.Rect(m_left * 0.5, m_top * 0.5, w_pt - m_right * 0.5, h_pt - m_bottom * 0.5)
            shape = page.new_shape()
            shape.draw_rect(b_rect)
            shape.finish(color=(border_rgb[0] / 255, border_rgb[1] / 255, border_rgb[2] / 255), width=border_w)
            shape.commit()

        # Header
        if header_config.get("enabled") or (show_pg and pg_pos == "top"):
            if is_first and header_config.get("differentFirstPage"):
                h_text = _strip_html(header_config.get("firstPageHtml"))
            elif is_even and header_config.get("differentOddEven"):
                h_text = _strip_html(header_config.get("evenPageHtml"))
            else:
                h_text = " · ".join(
                    t for t in [
                        str(header_config.get("courtOrOrgName") or "").strip(),
                        str(header_config.get("documentTitleText") or "").strip(),
                        _strip_html(header_config.get("contentHtml")),
                    ] if t
                )
            h_rect = pymupdf.Rect(m_left, max(12.0, m_top - 4.0), w_pt - m_right, m_top + header_reserve)
            if logo_bytes and not (is_first and header_config.get("differentFirstPage")):
                page.insert_image(pymupdf.Rect(m_left, max(10.0, m_top - 4.0), m_left + 22, max(10.0, m_top + 18)), stream=logo_bytes)
            if h_text:
                page.insert_textbox(
                    h_rect,
                    h_text,
                    fontsize=8.5,
                    color=(0.35, 0.35, 0.4),
                    align=align_map.get(str(header_config.get("align") or "center"), 1),
                )
            if show_pg and pg_pos == "top" and not (is_first and hide_first):
                pg_str = f"Page {_format_page_number(page_num, pg_fmt)}"
                page.insert_textbox(
                    h_rect,
                    pg_str,
                    fontsize=8.5,
                    color=(0.35, 0.35, 0.4),
                    align=align_map.get(pg_align, 2),
                )

        # Footer
        if footer_config.get("enabled", True) or (show_pg and pg_pos == "bottom"):
            if is_first and footer_config.get("differentFirstPage"):
                f_text = _strip_html(footer_config.get("firstPageHtml"))
            elif is_even and footer_config.get("differentOddEven"):
                f_text = _strip_html(footer_config.get("evenPageHtml"))
            else:
                f_text = " · ".join(
                    t for t in [
                        str(footer_config.get("documentReference") or "").strip(),
                        str(footer_config.get("dateText") or "").strip(),
                        _strip_html(footer_config.get("contentHtml")),
                    ] if t
                )
            f_rect = pymupdf.Rect(m_left, h_pt - m_bottom - footer_reserve + 4, w_pt - m_right, h_pt - max(10.0, m_bottom - 14.0))
            if f_text:
                page.insert_textbox(
                    f_rect,
                    f_text,
                    fontsize=8.5,
                    color=(0.35, 0.35, 0.4),
                    align=align_map.get(str(footer_config.get("align") or "left"), 0),
                )
            if show_pg and pg_pos == "bottom" and not (is_first and hide_first):
                pg_str = f"Page {_format_page_number(page_num, pg_fmt)}"
                page.insert_textbox(
                    f_rect,
                    pg_str,
                    fontsize=8.5,
                    color=(0.35, 0.35, 0.4),
                    align=align_map.get(pg_align, 2),
                )

    out_pdf = pdf_doc.tobytes(deflate=True)
    pdf_doc.close()
    return out_pdf, warnings


def export_to_html(
    *,
    title: str,
    content: str,
    editor_json: dict[str, Any] | None,
    content_html: str | None,
    page_settings: dict[str, Any],
    header_config: dict[str, Any],
    footer_config: dict[str, Any],
    include_authorities_index: bool = False,
) -> tuple[bytes, list[str]]:
    w_mm, h_mm, margins = _resolve_dimensions_mm(page_settings)
    body = _editor_json_to_html(editor_json, content, include_authorities_index) if editor_json else sanitize_rich_html(content_html or "")
    header_txt = escape(_strip_html(header_config.get("contentHtml")) or str(header_config.get("courtOrOrgName") or ""))
    footer_txt = escape(_strip_html(footer_config.get("contentHtml")) or str(footer_config.get("documentReference") or ""))
    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{escape(title)}</title>
<style>
  @page {{ size: {w_mm}mm {h_mm}mm; margin: {margins['top']}mm {margins['right']}mm {margins['bottom']}mm {margins['left']}mm; }}
  body {{ max-width: {w_mm}mm; margin: 24px auto; padding: {margins['top']}mm {margins['right']}mm {margins['bottom']}mm {margins['left']}mm; background: {escape(str(page_settings.get('background') or '#ffffff'))}; font-family: Georgia, "Times New Roman", serif; color: #1e293b; line-height: 1.5; }}
  table {{ width: 100%; border-collapse: collapse; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 6px; }}
  .doc-header, .doc-footer {{ font-size: 11px; color: #64748b; padding: 6px 0; }}
</style>
</head>
<body>
  {f'<div class="doc-header">{header_txt}</div>' if header_txt else ''}
  <main>{body}</main>
  {f'<div class="doc-footer">{footer_txt}</div>' if footer_txt else ''}
</body>
</html>"""
    return html_doc.encode("utf-8"), []


def export_to_txt(*, content: str, include_authorities_index: bool = False) -> tuple[bytes, list[str]]:
    out = content or ""
    if include_authorities_index and out.strip():
        citations = CitationExtractor().extract_unique(out)
        if citations:
            out += "\n\nAUTHORITIES\n" + "\n".join(f"- {c.canonical_citation}" for c in citations)
    return out.encode("utf-8"), []
