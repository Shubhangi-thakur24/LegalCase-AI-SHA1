"""Tests for Indian Kanoon snippet extraction and text retrieval."""

from __future__ import annotations

from backend.web_research.connectors.indian_kanoon import IndianKanoonConnector


SAMPLE_SEARCH_HTML = """
<html>
<body>
    <div class="results_middle">
        <div class="result">
            <div class="result_title">
                <a href="/doc/11570124/">Shayara Bano vs Union Of India And Others on 22 August, 2017</a>
            </div>
            <div class="headline">
                Bench: J.S. Khehar, Kurian Joseph, R.F. Nariman, U.U. Lalit, Abdul Nazeer - Triple Talaq held unconstitutional and violative of fundamental rights under Article 14.
            </div>
            <div class="docsource">Supreme Court of India</div>
        </div>
        <div class="result">
            <div class="result_title">
                <a href="/doc/257876/">Kesavananda Bharati vs State Of Kerala on 24 April, 1973</a>
            </div>
            <div class="headline">
                The basic structure of the Constitution is inviolable and cannot be destroyed by Parliament amending power.
            </div>
            <div class="docsource">Supreme Court of India</div>
        </div>
    </div>
</body>
</html>
"""

SAMPLE_DOC_HTML = """
<html>
<head><title>Shayara Bano vs Union Of India</title></head>
<body>
    <nav>Navigation links</nav>
    <div class="judgment">
        <p>1. The petitioners challenge the practice of Talaq-e-biddat.</p>
        <p>2. We declare the practice to be unconstitutional.</p>
    </div>
    <footer>Footer notes</footer>
</body>
</html>
"""


def test_parse_search_html_extracts_snippet_and_court():
    connector = IndianKanoonConnector(enabled=True)
    results = connector.parse_search_html(SAMPLE_SEARCH_HTML, top_k=5)

    assert len(results) == 2

    first = results[0]
    assert first.title == "Shayara Bano vs Union Of India And Others on 22 August, 2017"
    assert first.url == "https://indiankanoon.org/doc/11570124/"
    assert first.snippet is not None
    assert "Triple Talaq held unconstitutional" in first.snippet
    assert first.raw.get("court") == "Supreme Court of India"

    second = results[1]
    assert "Kesavananda Bharati" in second.title
    assert second.snippet is not None
    assert "basic structure" in second.snippet.lower()


def test_parse_document_html_strips_boilerplate():
    connector = IndianKanoonConnector(enabled=True)
    title, text, publication_date = connector.parse_document_html(SAMPLE_DOC_HTML)

    assert title == "Shayara Bano vs Union Of India"
    assert publication_date is None
    assert "Navigation links" not in text
    assert "Footer notes" not in text
    assert "Talaq-e-biddat" in text
    assert "unconstitutional" in text


if __name__ == "__main__":
    test_parse_search_html_extracts_snippet_and_court()
    test_parse_document_html_strips_boilerplate()
    print("ALL TESTS PASSED!")
