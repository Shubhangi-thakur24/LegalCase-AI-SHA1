"""Sanitization and text extraction helpers for Legal Editor documents."""

from __future__ import annotations

import re
from html import escape
from html.parser import HTMLParser
from typing import Any

_ALLOWED_TAGS = {
    "p",
    "br",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "strike",
    "del",
    "sup",
    "sub",
    "span",
    "mark",
    "h1",
    "h2",
    "h3",
    "h4",
    "blockquote",
    "pre",
    "code",
    "hr",
    "ul",
    "ol",
    "li",
    "a",
    "img",
    "table",
    "thead",
    "tbody",
    "tfoot",
    "tr",
    "th",
    "td",
    "colgroup",
    "col",
    "div",
    "figure",
    "figcaption",
}

_VOID_TAGS = {"br", "hr", "img", "col"}
_DROP_CONTENT_TAGS = {"script", "style", "iframe", "object", "embed", "svg", "math"}

_SAFE_STYLE_PROPS = {
    "color",
    "background-color",
    "background",
    "font-family",
    "font-size",
    "font-weight",
    "font-style",
    "text-decoration",
    "text-align",
    "line-height",
    "margin",
    "margin-top",
    "margin-bottom",
    "margin-left",
    "margin-right",
    "padding",
    "padding-top",
    "padding-bottom",
    "padding-left",
    "padding-right",
    "text-indent",
    "border",
    "border-top",
    "border-bottom",
    "border-left",
    "border-right",
    "border-color",
    "border-style",
    "border-width",
    "border-radius",
    "width",
    "max-width",
    "min-width",
    "height",
    "max-height",
    "display",
    "break-before",
    "page-break-before",
    "break-after",
    "page-break-after",
    "vertical-align",
    "list-style-type",
}

_DANGEROUS_CSS_RE = re.compile(r"(expression\s*\(|javascript:|vbscript:|url\s*\(|@import)", re.IGNORECASE)
_SAFE_LINK_RE = re.compile(r"^(https?://|mailto:|#)", re.IGNORECASE)
_SAFE_IMG_DATA_RE = re.compile(r"^data:image/(png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=\s]+$", re.IGNORECASE)


def _sanitize_style(raw: str) -> str:
    if not raw or _DANGEROUS_CSS_RE.search(raw):
        return ""
    kept: list[str] = []
    for part in raw.split(";"):
        if ":" not in part:
            continue
        prop, val = part.split(":", 1)
        prop_clean = prop.strip().lower()
        val_clean = val.strip()
        if prop_clean in _SAFE_STYLE_PROPS and val_clean and not _DANGEROUS_CSS_RE.search(val_clean):
            kept.append(f"{prop_clean}: {val_clean}")
    return "; ".join(kept)


def _sanitize_attrs(tag: str, attrs: list[tuple[str, str | None]]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for name, value in attrs:
        attr = name.lower().strip()
        if attr.startswith("on"):
            continue
        val = (value or "").strip()
        if attr == "style":
            safe_style = _sanitize_style(val)
            if safe_style:
                out.append(("style", safe_style))
        elif attr in {"class", "align", "colspan", "rowspan", "data-page-break", "data-type", "data-note-id", "data-note-kind", "data-list-style", "data-width", "data-align"}:
            out.append((attr, val[:256]))
        elif tag == "a" and attr == "href":
            if _SAFE_LINK_RE.match(val):
                out.append(("href", val[:2000]))
                out.append(("rel", "noopener noreferrer"))
        elif tag == "a" and attr == "target" and val in {"_blank", "_self"}:
            out.append(("target", val))
        elif tag == "img" and attr == "src":
            if _SAFE_IMG_DATA_RE.match(val) or val.startswith("https://") or val.startswith("/api/"):
                out.append(("src", val))
        elif tag == "img" and attr in {"alt", "width", "height"}:
            out.append((attr, val[:256]))
        elif tag == "col" and attr == "style":
            safe_style = _sanitize_style(val)
            if safe_style:
                out.append(("style", safe_style))
    return out


class _SafeRichHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._drop_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in _DROP_CONTENT_TAGS:
            self._drop_depth += 1
            return
        if self._drop_depth > 0 or t not in _ALLOWED_TAGS:
            return
        safe_attrs = _sanitize_attrs(t, attrs)
        attr_str = "".join(f' {k}="{escape(v, quote=True)}"' for k, v in safe_attrs)
        self.parts.append(f"<{t}{attr_str}>")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if self._drop_depth > 0 or t not in _ALLOWED_TAGS:
            return
        safe_attrs = _sanitize_attrs(t, attrs)
        attr_str = "".join(f' {k}="{escape(v, quote=True)}"' for k, v in safe_attrs)
        self.parts.append(f"<{t}{attr_str} />")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in _DROP_CONTENT_TAGS:
            if self._drop_depth > 0:
                self._drop_depth -= 1
            return
        if self._drop_depth > 0 or t not in _ALLOWED_TAGS or t in _VOID_TAGS:
            return
        self.parts.append(f"</{t}>")

    def handle_data(self, data: str) -> None:
        if self._drop_depth == 0:
            self.parts.append(escape(data))


def sanitize_rich_html(html: str | None) -> str:
    """Sanitize editor/header/footer HTML to prevent stored XSS while keeping formatting."""
    if not html:
        return ""
    parser = _SafeRichHTMLParser()
    parser.feed(html)
    parser.close()
    return "".join(parser.parts)


def extract_plain_text_from_editor_json(node: Any) -> str:
    """Recursively extract readable plain text from Tiptap/ProseMirror JSON."""
    if not isinstance(node, dict):
        return ""
    node_type = node.get("type")
    if node_type == "text":
        return str(node.get("text") or "")
    if node_type == "hardBreak":
        return "\n"
    if node_type == "pageBreak":
        return "\n\n"

    children = node.get("content")
    if not isinstance(children, list):
        return ""

    parts: list[str] = []
    for child in children:
        text = extract_plain_text_from_editor_json(child)
        if text:
            parts.append(text)
    joiner = "\n" if node_type in {"doc", "bulletList", "orderedList", "table", "blockquote", "legalTextBox", "legalSignatureBlock"} else ""
    if node_type in {"paragraph", "heading", "listItem", "tableRow"}:
        return "".join(parts)
    if node_type in {"tableCell", "tableHeader"}:
        return " ".join(parts)
    return joiner.join(parts)


def make_preview_excerpt(text: str, max_chars: int = 240) -> str:
    collapsed = re.sub(r"\s+", " ", (text or "")).strip()
    if len(collapsed) <= max_chars:
        return collapsed
    return collapsed[: max_chars - 1].rstrip() + "…"
