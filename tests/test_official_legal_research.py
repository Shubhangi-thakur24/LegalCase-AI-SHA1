import pytest
from backend.web_research.security import is_official_gov_host, clean_official_reference_url
from backend.services.ecourts_client import ECourtsClient, resolve_old_law_mapping
from backend.schemas.web_research import WebResearchSource, RecommendedArticle, SaveResearchDocumentRequest


def test_official_gov_host_allowlist():
    assert is_official_gov_host("indiacode.gov.in")
    assert is_official_gov_host("indiacode.nic.in")
    assert is_official_gov_host("egazette.gov.in")
    assert is_official_gov_host("legislative.gov.in")
    assert is_official_gov_host("sci.gov.in")
    assert is_official_gov_host("main.sci.gov.in")
    assert is_official_gov_host("judgments.ecourts.gov.in")
    assert is_official_gov_host("ecourts.gov.in")
    assert is_official_gov_host("services.ecourts.gov.in")

    # Commercial / third-party / news sites rejected
    assert not is_official_gov_host("livelaw.in")
    assert not is_official_gov_host("barandbench.com")
    assert not is_official_gov_host("indiankanoon.org")
    assert not is_official_gov_host("scconline.com")
    assert not is_official_gov_host("google.com")
    assert not is_official_gov_host("example.gov.in.attacker.com")


def test_clean_official_reference_url():
    # Valid official URLs
    assert clean_official_reference_url("https://indiacode.nic.in/handle/123456789/2247") == "https://indiacode.nic.in/handle/123456789/2247"
    assert clean_official_reference_url("https://main.sci.gov.in/supremecourt/jdisp/123.pdf") == "https://main.sci.gov.in/supremecourt/jdisp/123.pdf"
    assert clean_official_reference_url("https://services.ecourts.gov.in/ecourtindia_v2/?cnr=MHCC010012342023") == "https://services.ecourts.gov.in/ecourtindia_v2/?cnr=MHCC010012342023"

    # Third-party / commercial / blog URLs stripped to None
    assert clean_official_reference_url("https://livelaw.in/top-stories/supreme-court-judgment-123") is None
    assert clean_official_reference_url("https://barandbench.com/news/article") is None
    assert clean_official_reference_url("https://indiankanoon.org/doc/12345/") is None
    assert clean_official_reference_url("https://commercial-blog.com/legal-analysis") is None
    assert clean_official_reference_url(None) is None
    assert clean_official_reference_url("") is None


def test_old_law_mapping_resolver():
    assert resolve_old_law_mapping("Section 420 IPC Cheating") == "IPC Section 420 -> BNS Section 318"
    assert resolve_old_law_mapping("Section 318 BNS Cheating") == "IPC Section 420 -> BNS Section 318"
    assert resolve_old_law_mapping("Anticipatory bail under Section 438 CrPC") == "CrPC Section 438 -> BNSS Section 482"
    assert resolve_old_law_mapping("Application under Section 482 BNSS") == "CrPC Section 438 -> BNSS Section 482"
    assert resolve_old_law_mapping("Quashing petition under Section 482 CrPC") == "CrPC Section 482 -> BNSS Section 528"
    assert resolve_old_law_mapping("Electronic certificate under Section 65B Evidence Act") == "IEA Section 65B -> BSA Section 63"


def test_webresearch_schemas_extended():
    source = WebResearchSource(
        id="S1",
        label="STATUTE-1",
        kind="statute",
        excerpt="Whoever cheats shall be punished...",
        full_text="Complete section 318 text...",
        official_reference_url="https://indiacode.nic.in/handle/123456789/2247",
        authority_type="statute",
        old_law_mapping="IPC Section 420 -> BNS Section 318",
    )
    assert source.full_text == "Complete section 318 text..."
    assert source.official_reference_url == "https://indiacode.nic.in/handle/123456789/2247"
    assert source.authority_type == "statute"
    assert source.old_law_mapping == "IPC Section 420 -> BNS Section 318"

    article = RecommendedArticle(
        title="BNS Section 318",
        statute="Bharatiya Nyaya Sanhita, 2023",
        provision="Section 318",
        excerpt="Cheating",
        full_text="Full text of Section 318...",
        official_reference_url="https://indiacode.nic.in/handle/123456789/2247",
        authority_type="statute",
        old_law_mapping="IPC Section 420 -> BNS Section 318",
    )
    assert article.full_text == "Full text of Section 318..."
    assert article.official_reference_url == "https://indiacode.nic.in/handle/123456789/2247"

    save_req = SaveResearchDocumentRequest(
        title="Section 318 BNS",
        full_text="Verbatim statutory text",
        official_reference_url="https://indiacode.nic.in/handle/123456789/2247",
        authority_type="statute",
        old_law_mapping="IPC Section 420 -> BNS Section 318",
    )
    assert save_req.title == "Section 318 BNS"


def test_ecourts_client_verbatim_statute_search(monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock, MagicMock
    import httpx

    unconfigured = ECourtsClient(api_key="")
    assert asyncio.run(unconfigured.search_statutes_and_articles("Section 420 cheating", limit=3)) == []

    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "results": [
            {
                "act_name": "Indian Penal Code, 1860",
                "section": "Section 420",
                "text": "Whoever cheats and thereby dishonestly induces the person deceived...",
                "official_reference_url": "https://www.indiacode.nic.in/handle/123456789/2263",
            }
        ]
    }
    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=fake_resp)
    monkeypatch.setattr(httpx, "AsyncClient", lambda **_: mock_client)

    configured = ECourtsClient(api_key="test-key", base_url="https://provider.test")
    results = asyncio.run(configured.search_statutes_and_articles("Section 420 cheating", limit=3))

    assert len(results) == 1
    item = results[0]
    assert "full_text" in item
    assert len(item["full_text"]) > 20
    assert item["official_reference_url"].startswith("https://")
    assert "indiacode.nic.in" in item["official_reference_url"]
    assert item["authority_type"] == "statute"
    assert item["old_law_mapping"] == "IPC Section 420 -> BNS Section 318"
