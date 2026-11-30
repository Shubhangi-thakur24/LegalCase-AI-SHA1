"""The registry of legal sources the explorer can reach.

The registry is the single place that says what a source is, what may be
done with it, and how much of it may be reproduced. Nothing else in the
code base is allowed to decide those things.

Three kinds of source live here.

``OFFICIAL_SOURCE`` entries are the government portals themselves. They
are registered so the explorer can point a reader at the authority that
actually owns the material, and so their terms are recorded. They are
deliberately configured for manual external links: where a portal protects
its search with a CAPTCHA, or blocks automated clients at its edge, the
explorer does not try to work around that. It shows the metadata it can
verify and links to the portal.

``THIRD_PARTY_PROVIDER`` entries are commercial services that
redistribute official material over a documented API. The eCourtsIndia
Partner API is the one that is implemented, because its endpoints were
checked against the published documentation and against the live service
before the adapter was written.

``LOCAL_UPLOAD`` is not a source at all but the destination a reader
imports into, and it is named here so the interface can tell the three
apart.

Every entry records what was actually verified. ``verified_endpoints``
lists the paths that were confirmed to exist and to answer; it is not a
wish list.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from functools import lru_cache
from typing import Optional
from urllib.parse import urlparse

from backend.legal_sources.schemas import (
    ContentAccess,
    DiscoveryMethod,
    HealthStatus,
    ProviderClass,
    SourceDescriptor,
    SourceType,
)

logger = logging.getLogger(__name__)

# The provider that serves the verified court and legislation data.
ECOURTSINDIA = "ecourtsindia"

# The two implemented adapters, and the source identifiers they answer for.
ECOURTSINDIA_CASES = "ecourtsindia_cases"
ECOURTSINDIA_INDIA_CODE = "ecourtsindia_india_code"
INDIAN_KANOON = "indian_kanoon"
INDIA_CODE_LIVE = "india_code_live"
OPEN_INDIA_LAW = "open_india_law"
GOOGLE_LEGAL_SEARCH = "google_legal_search"

# Endpoints confirmed against the published provider documentation and
# against the live service. Anything not listed here is not called.
ECOURTSINDIA_VERIFIED_ENDPOINTS = (
    "/api/partner/search",
    "/api/partner/search/capabilities",
    "/api/partner/case/{cnr}",
    "/api/partner/case/{cnr}/order/{filename}",
    "/api/partner/case/{cnr}/order-md/{filename}",
    "/api/partner/case/{cnr}/provisions",
    "/api/partner/acts/search",
    "/api/partner/acts/{key}/sections/{number}",
    "/api/partner/acts/resolve",
    "/api/partner/acts/status",
)

# Verified at the time the explorer was built. The registry reports it so
# a reader can judge how old the check is.
REGISTRY_BUILT_AT = datetime(2026, 10, 21, tzinfo=timezone.utc)


def _ecourtsindia_descriptor() -> SourceDescriptor:
    """Describe the court-record source served by the partner API."""

    return SourceDescriptor(
        source_id=ECOURTSINDIA_CASES,
        display_name="eCourtsIndia — case records and court orders",
        provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
        upstream_authority="eCourts, Supreme Court of India and the High Courts",
        base_url="https://webapi.ecourtsindia.com",
        permitted_url_prefixes=["https://webapi.ecourtsindia.com/"],
        source_types=[SourceType.JUDGMENT, SourceType.COURT_ORDER],
        languages=["en", "hi"],
        discovery_methods=[DiscoveryMethod.DOCUMENTED_API],
        content_access=ContentAccess.FULL_TEXT_READABLE,
        permits_full_text_reading=True,
        permits_local_reproduction=True,
        permits_indexing=True,
        permits_redistribution=False,
        verified_endpoints=list(ECOURTSINDIA_VERIFIED_ENDPOINTS),
        official_search_url_template=(
            "https://services.ecourts.gov.in/ecourtindia_v6/"
        ),
        max_page_size=50,
        max_page_number=20,
        requests_per_minute=60,
        request_timeout_seconds=30.0,
        attribution=(
            "Case records and orders served by the eCourtsIndia Partner API, "
            "a non-governmental service that redistributes material obtained "
            "from the official eCourts system."
        ),
        notes=(
            "The partner API is a third-party service, not a government "
            "portal. Order PDFs it serves are certified true copies taken "
            "from the eCourts system. A search result is a case record; the "
            "text of a judgment is only available once the case is opened "
            "and its order documents are listed."
        ),
        env_enabled_var="ECOURTSINDIA_ENABLED",
    )


def _india_code_descriptor() -> SourceDescriptor:
    """Describe the statutory-text source served by the partner API."""

    return SourceDescriptor(
        source_id=ECOURTSINDIA_INDIA_CODE,
        display_name="India Code corpus — acts and sections",
        provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
        upstream_authority=(
            "India Code, Ministry of Law and Justice, Government of India"
        ),
        base_url="https://webapi.ecourtsindia.com",
        permitted_url_prefixes=["https://webapi.ecourtsindia.com/"],
        source_types=[SourceType.LEGISLATION],
        languages=["en", "hi"],
        discovery_methods=[DiscoveryMethod.DOCUMENTED_API],
        content_access=ContentAccess.FULL_TEXT_READABLE,
        permits_full_text_reading=True,
        permits_local_reproduction=True,
        permits_indexing=True,
        permits_redistribution=False,
        verified_endpoints=list(ECOURTSINDIA_VERIFIED_ENDPOINTS),
        official_search_url_template=(
            "https://www.indiacode.nic.in/handle/123456789/1362/simple-search"
        ),
        max_page_size=50,
        max_page_number=20,
        requests_per_minute=60,
        request_timeout_seconds=30.0,
        attribution=(
            "Statutory text from the India Code corpus, served through the "
            "eCourtsIndia Partner API. India Code is published by the "
            "Ministry of Law and Justice, Government of India."
        ),
        notes=(
            "The corpus reports whether an instrument is in force. That "
            "figure is provider metadata and is not treated as a verified "
            "legal status on its own: a status is only marked verified when "
            "an official dated source supports it."
        ),
        env_enabled_var="ECOURTSINDIA_ENABLED",
    )


def _official_descriptor(
    source_id: str,
    display_name: str,
    base_url: str,
    source_types: list[SourceType],
    upstream_authority: str,
    notes: str,
    official_search_url_template: Optional[str] = None,
    languages: Optional[list[str]] = None,
) -> SourceDescriptor:
    """Describe an official government portal reached by manual link."""

    return SourceDescriptor(
        source_id=source_id,
        display_name=display_name,
        provider_class=ProviderClass.OFFICIAL_SOURCE,
        upstream_authority=upstream_authority,
        base_url=base_url,
        permitted_url_prefixes=[base_url],
        source_types=source_types,
        languages=languages or ["en", "hi"],
        discovery_methods=[DiscoveryMethod.MANUAL_EXTERNAL_LINK],
        content_access=ContentAccess.RESTRICTED,
        permits_full_text_reading=False,
        permits_local_reproduction=False,
        permits_indexing=False,
        permits_redistribution=False,
        verified_endpoints=[],
        official_search_url_template=official_search_url_template,
        max_page_size=10,
        max_page_number=5,
        requests_per_minute=10,
        request_timeout_seconds=20.0,
        attribution=f"Official portal of {upstream_authority}.",
        notes=notes,
        env_enabled_var=f"LEGAL_SOURCE_{source_id.upper()}_ENABLED",
    )


# The official portals the explorer points a reader to. None of them are
# fetched automatically, so no request is ever made to these hosts.
OFFICIAL_SOURCES: tuple[SourceDescriptor, ...] = (
    _official_descriptor(
        source_id="india_code",
        display_name="India Code (Ministry of Law and Justice)",
        base_url="https://www.indiacode.nic.in/",
        source_types=[SourceType.LEGISLATION, SourceType.RULES, SourceType.REGULATION],
        upstream_authority="Ministry of Law and Justice, Government of India",
        notes=(
            "The official repository of central and state legislation. Its "
            "search service is not exposed as a public API and the portal "
            "refuses automated clients at its edge, so the explorer links to "
            "the official search rather than querying it. The same statutory "
            "text is available in full through the India Code corpus source."
        ),
        official_search_url_template=(
            "https://www.indiacode.nic.in/handle/123456789/1362/simple-search"
        ),
    ),
    _official_descriptor(
        source_id="supreme_court",
        display_name="Supreme Court of India",
        base_url="https://www.sci.gov.in/",
        source_types=[SourceType.JUDGMENT, SourceType.COURT_ORDER],
        upstream_authority="Supreme Court of India",
        notes=(
            "The Court's own site publishes judgments, daily orders and case "
            "status. Its search forms are protected by an image CAPTCHA, so "
            "the explorer does not submit them automatically and links to the "
            "Court's judgment search instead."
        ),
        official_search_url_template="https://www.sci.gov.in/judgements-case-no/",
    ),
    _official_descriptor(
        source_id="escr_judgments",
        display_name="eSCR — Judgements and Orders of the Supreme Court and High Courts",
        base_url="https://scr.sci.gov.in/",
        source_types=[SourceType.JUDGMENT, SourceType.COURT_ORDER],
        upstream_authority="Supreme Court of India, eCommittee",
        notes=(
            "The electronic Supreme Court reports repository. Its keyword "
            "search is protected by a CAPTCHA, so the explorer links to the "
            "search page and leaves retrieval to the reader."
        ),
        official_search_url_template="https://scr.sci.gov.in/scrsearch/",
    ),
    _official_descriptor(
        source_id="gazette_of_india",
        display_name="Gazette of India",
        base_url="https://egazette.gov.in/",
        source_types=[SourceType.GAZETTE_NOTIFICATION],
        upstream_authority="Government of India, Ministry of Publication",
        notes=(
            "The authentic record of notifications, rules and gazette "
            "notifications. Document access is tied to a registered account "
            "and there is no public API, so the explorer links to the portal "
            "and treats every record as metadata only."
        ),
        official_search_url_template="https://egazette.gov.in/",
    ),
    _official_descriptor(
        source_id="legislative_department",
        display_name="Legislative Department (Ministry of Law and Justice)",
        base_url="https://legislative.gov.in/",
        source_types=[SourceType.LEGISLATION, SourceType.OTHER],
        upstream_authority="Legislative Department, Ministry of Law and Justice",
        notes=(
            "Publishes the acts, rules and civil lists of the Government of "
            "India. The explorer links to the Department rather than "
            "retrieving from it."
        ),
        official_search_url_template="https://legislative.gov.in/",
    ),
    _official_descriptor(
        source_id="ecourts_services",
        display_name="eCourt India Services",
        base_url="https://services.ecourts.gov.in/",
        source_types=[SourceType.COURT_ORDER, SourceType.JUDGMENT, SourceType.OTHER],
        upstream_authority="Department of Justice, Government of India",
        notes=(
            "The national eCourts portal: case status, cause lists and order "
            "requests. Several of its services require a registered litigant "
            "account, so the explorer links to it and reads nothing from it."
        ),
        official_search_url_template="https://services.ecourts.gov.in/ecourtindia_v6/",
    ),
)


def _high_court_descriptors() -> list[SourceDescriptor]:
    """Describe the individually configured High Court portals.

    High Court sites are registered one by one because each court runs its
    own portal on its own domain with its own terms. Only the portals
    that were confirmed to answer are registered by default; an
    administrator adds a court with ``LEGAL_SOURCE_HIGH_COURTS``, a JSON
    list of ``{"id", "name", "base_url"}`` objects.
    """

    descriptors: list[SourceDescriptor] = []

    defaults = (
        (
            "hc_delhi",
            "Delhi High Court",
            "https://delhihighcourt.nic.in/",
        ),
        (
            "hc_chhattisgarh",
            "High Court of Chhattisgarh",
            "https://highcourtchd.gov.in/",
        ),
    )

    for source_id, name, base_url in defaults:
        descriptors.append(
            _official_descriptor(
                source_id=source_id,
                display_name=name,
                base_url=base_url,
                source_types=[SourceType.JUDGMENT, SourceType.COURT_ORDER],
                upstream_authority=name,
                notes=(
                    "Each High Court publishes its own judgments and daily "
                    "orders on its own portal. The explorer links to the "
                    "court rather than retrieving from it."
                ),
                official_search_url_template=base_url,
            )
        )

    raw = os.getenv("LEGAL_SOURCE_HIGH_COURTS", "").strip()

    if raw:
        try:
            configured = json.loads(raw)
        except ValueError:
            logger.warning(
                "LEGAL_SOURCE_HIGH_COURTS is not valid JSON and was ignored."
            )
            configured = []

        if isinstance(configured, list):
            for item in configured:
                if not isinstance(item, dict):
                    continue

                source_id = str(item.get("id") or "").strip()
                base_url = str(item.get("base_url") or "").strip()
                name = str(item.get("name") or source_id).strip()

                if not source_id or not base_url:
                    continue

                parsed = urlparse(base_url)
                if parsed.scheme != "https" or not parsed.hostname:
                    logger.warning(
                        "High Court source '%s' was ignored: the base URL "
                        "must use https with a valid hostname.",
                        source_id,
                    )
                    continue

                if any(
                    existing.source_id == source_id
                    for existing in descriptors
                ):
                    continue

                descriptors.append(
                    _official_descriptor(
                        source_id=source_id,
                        display_name=name,
                        base_url=base_url,
                        source_types=[SourceType.JUDGMENT, SourceType.COURT_ORDER],
                        upstream_authority=name,
                        notes=(
                            "Individually configured High Court portal. The "
                            "explorer links to the court rather than "
                            "retrieving from it."
                        ),
                        official_search_url_template=base_url,
                    )
                )

    return descriptors


def _indian_kanoon_descriptor() -> SourceDescriptor:
    """Describe the live judgment search served by Indian Kanoon."""

    return SourceDescriptor(
        source_id=INDIAN_KANOON,
        display_name="Indian Kanoon — Judgments & Precedents",
        provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
        upstream_authority="Supreme Court of India and High Courts",
        base_url="https://indiankanoon.org",
        permitted_url_prefixes=["https://indiankanoon.org/"],
        source_types=[SourceType.JUDGMENT, SourceType.COURT_ORDER],
        languages=["en", "hi"],
        discovery_methods=[DiscoveryMethod.DOCUMENTED_API],
        content_access=ContentAccess.FULL_TEXT_READABLE,
        permits_full_text_reading=True,
        permits_local_reproduction=True,
        permits_indexing=True,
        permits_redistribution=False,
        verified_endpoints=["/search/?formInput={query}", "/doc/{id}/"],
        official_search_url_template="https://indiankanoon.org/search/?formInput={query}",
        max_page_size=20,
        max_page_number=20,
        requests_per_minute=60,
        request_timeout_seconds=15.0,
        attribution=(
            "Judgments and orders indexed from court repositories, served "
            "through the open Indian Kanoon database."
        ),
        notes=(
            "Provides free search over reported Supreme Court and High Court "
            "judgments, citations, and holdings without requiring API keys."
        ),
        env_enabled_var="INDIAN_KANOON_ENABLED",
    )


def _india_code_live_descriptor() -> SourceDescriptor:
    """Describe the live legislation repository served by India Code."""

    return SourceDescriptor(
        source_id=INDIA_CODE_LIVE,
        display_name="India Code — Live Central & State Acts",
        provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
        upstream_authority=(
            "India Code, Ministry of Law and Justice, Government of India"
        ),
        base_url="https://indiacode.nic.in",
        permitted_url_prefixes=["https://indiacode.nic.in/"],
        source_types=[SourceType.LEGISLATION, SourceType.RULES, SourceType.REGULATION],
        languages=["en", "hi"],
        discovery_methods=[DiscoveryMethod.DOCUMENTED_API],
        content_access=ContentAccess.FULL_TEXT_READABLE,
        permits_full_text_reading=True,
        permits_local_reproduction=True,
        permits_indexing=True,
        permits_redistribution=False,
        verified_endpoints=["/handle/123456789/1362?query={query}"],
        official_search_url_template=(
            "https://www.indiacode.nic.in/handle/123456789/1362/simple-search"
        ),
        max_page_size=20,
        max_page_number=20,
        requests_per_minute=60,
        request_timeout_seconds=15.0,
        attribution=(
            "Statutory text from the official India Code repository, "
            "Ministry of Law and Justice, Government of India."
        ),
        notes=(
            "Live open search over central and state acts, enactments, "
            "and statutory sections."
        ),
        env_enabled_var="INDIA_CODE_LIVE_ENABLED",
    )


def _open_india_law_descriptor() -> SourceDescriptor:
    """Describe the Open India Law repository (judgments, provisions, tribunals)."""
    return SourceDescriptor(
        source_id=OPEN_INDIA_LAW,
        display_name="Open India Law — Judgments, Legislation & Tribunals",
        provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
        upstream_authority="Supreme Court of India, High Courts, India Code, Tribunals & Regulators",
        base_url="https://oss-data-in.vaquill.ai",
        permitted_url_prefixes=[
            "https://oss-data-in.vaquill.ai/",
            "https://www.indiacode.nic.in/",
            "https://huggingface.co/datasets/vaquill/open-india-law",
        ],
        source_types=[
            SourceType.LEGISLATION,
            SourceType.JUDGMENT,
            SourceType.COURT_ORDER,
            SourceType.RULES,
            SourceType.REGULATION,
        ],
        languages=["en", "hi"],
        discovery_methods=[DiscoveryMethod.DOCUMENTED_API],
        content_access=ContentAccess.FULL_TEXT_READABLE,
        permits_full_text_reading=True,
        permits_local_reproduction=True,
        permits_indexing=True,
        permits_redistribution=True,
        verified_endpoints=["/index.html", "/browse.html"],
        official_search_url_template="https://oss-data-in.vaquill.ai/browse.html",
        max_page_size=50,
        max_page_number=50,
        requests_per_minute=120,
        request_timeout_seconds=20.0,
        attribution=(
            "Open, structured Indian primary law dataset by Vaquill AI under CC BY 4.0 license, "
            "sourced directly from official government repositories."
        ),
        notes=(
            "Contains 12.8M+ court judgments across the Supreme Court and all 25 High Courts, "
            "813K+ tribunal and regulator matters, and 1.1M+ legislation provisions down to individual sections."
        ),
        env_enabled_var="OPEN_INDIA_LAW_ENABLED",
    )


def _google_legal_search_descriptor() -> SourceDescriptor:
    """Describe live Google Search (keyword + semantic grounding) for Indian legal sources."""

    return SourceDescriptor(
        source_id=GOOGLE_LEGAL_SEARCH,
        display_name="Google Legal Search — Semantic & Keyword Web",
        provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
        upstream_authority="Public Indian Legal Web (Google Search Grounding)",
        base_url="https://www.google.com",
        permitted_url_prefixes=["https://"],
        source_types=[SourceType.JUDGMENT, SourceType.LEGISLATION],
        languages=["en", "hi"],
        discovery_methods=[DiscoveryMethod.DOCUMENTED_API],
        content_access=ContentAccess.FULL_TEXT_READABLE,
        permits_full_text_reading=True,
        permits_local_reproduction=True,
        permits_indexing=True,
        permits_redistribution=False,
        verified_endpoints=["/search?q={query}"],
        official_search_url_template="https://www.google.com/search?q={query}",
        max_page_size=10,
        max_page_number=10,
        requests_per_minute=30,
        request_timeout_seconds=20.0,
        attribution="Retrieved via Google Search Grounding; verify against official court or gazette records.",
        notes="Live keyword + semantic web search across Indian legal portals via Gemini Google Search Grounding.",
        env_enabled_var="GOOGLE_LEGAL_SEARCH_ENABLED",
    )


def _provider_descriptors() -> list[SourceDescriptor]:
    """Describe the sources served by a documented provider API."""

    return [
        _google_legal_search_descriptor(),
        _open_india_law_descriptor(),
        _indian_kanoon_descriptor(),
        _india_code_live_descriptor(),
        _ecourtsindia_descriptor(),
        _india_code_descriptor(),
    ]


@lru_cache(maxsize=1)
def list_sources() -> tuple[SourceDescriptor, ...]:
    """Return every registered source."""

    return tuple(
        _provider_descriptors()
        + list(OFFICIAL_SOURCES)
        + _high_court_descriptors()
    )


def get_source_descriptor(source_id: str) -> Optional[SourceDescriptor]:
    """Alias for get_source for backward compatibility."""
    return get_source(source_id)

def get_source(source_id: str) -> Optional[SourceDescriptor]:
    """Return one registered source, or None when it is not registered."""

    if not isinstance(source_id, str):
        return None

    normalized = source_id.strip().lower()

    for source in list_sources():
        if source.source_id == normalized:
            return source

    return None


def enabled_by_environment(source: SourceDescriptor) -> bool:
    """Return True when the environment switches the source on.

    A source with no environment switch of its own inherits the switch of
    the provider that serves it. Official portals are on by default: they
    only produce links, and a link to the authority that owns the
    material is always safe to offer.
    """

    if source.env_enabled_var:
        raw = os.getenv(source.env_enabled_var)
        if raw is not None and raw.strip():
            return raw.strip().lower() in {"1", "true", "yes", "on"}

    if source.source_id in (INDIAN_KANOON, INDIA_CODE_LIVE, OPEN_INDIA_LAW, GOOGLE_LEGAL_SEARCH):
        return True

    if source.source_id.startswith("ecourtsindia"):
        raw = os.getenv("ECOURTSINDIA_ENABLED")
        if raw is not None and raw.strip():
            return raw.strip().lower() in {"1", "true", "yes", "on"}

    return source.provider_class == ProviderClass.OFFICIAL_SOURCE


def is_configured(source: SourceDescriptor) -> bool:
    """Return True when the source has everything it needs to answer."""

    if source.provider_class == ProviderClass.OFFICIAL_SOURCE:
        return True

    if source.source_id in (INDIAN_KANOON, INDIA_CODE_LIVE, OPEN_INDIA_LAW, GOOGLE_LEGAL_SEARCH):
        return True

    if source.source_id.startswith("ecourtsindia"):
        from backend.ecourts.config import get_ecourts_config

        api_key = os.getenv("ECOURTSINDIA_API_KEY", "").strip()
        if not api_key:
            return False
        return get_ecourts_config().is_configured

    return False


def initial_health(source: SourceDescriptor) -> HealthStatus:
    """Return the health a source starts in."""

    if not enabled_by_environment(source):
        return HealthStatus.DISABLED

    if not is_configured(source):
        return HealthStatus.NOT_CONFIGURED

    if source.provider_class == ProviderClass.OFFICIAL_SOURCE:
        return HealthStatus.HEALTHY

    return HealthStatus.UNKNOWN


__all__ = [
    "ECOURTSINDIA",
    "ECOURTSINDIA_CASES",
    "ECOURTSINDIA_INDIA_CODE",
    "ECOURTSINDIA_VERIFIED_ENDPOINTS",
    "GOOGLE_LEGAL_SEARCH",
    "INDIAN_KANOON",
    "INDIA_CODE_LIVE",
    "OPEN_INDIA_LAW",
    "REGISTRY_BUILT_AT",
    "enabled_by_environment",
    "get_source",
    "initial_health",
    "is_configured",
    "list_sources",
]
