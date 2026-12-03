from __future__ import annotations

import logging
import os
import re
from typing import Any, Literal

import httpx

from backend.web_research.security import clean_official_reference_url

logger = logging.getLogger(__name__)

CNR_PATTERN = re.compile(r"\b[A-Z]{4}\d{12}\b")

# Canonical crosswalk mappings for Indian criminal laws
LAW_MAPPINGS: dict[str, tuple[str, str]] = {
    # (statute_key, section_num): (old_statute, new_statute, old_law_mapping_str)
    "ipc_420": ("IPC Section 420", "BNS Section 318"),
    "bns_318": ("IPC Section 420", "BNS Section 318"),
    "ipc_302": ("IPC Section 302", "BNS Section 103(1)"),
    "bns_103": ("IPC Section 302", "BNS Section 103(1)"),
    "ipc_307": ("IPC Section 307", "BNS Section 109"),
    "bns_109": ("IPC Section 307", "BNS Section 109"),
    "ipc_376": ("IPC Section 376", "BNS Section 64"),
    "bns_64": ("IPC Section 376", "BNS Section 64"),
    "ipc_406": ("IPC Section 406", "BNS Section 316"),
    "bns_316": ("IPC Section 406", "BNS Section 316"),
    "ipc_498a": ("IPC Section 498A", "BNS Section 85"),
    "bns_85": ("IPC Section 498A", "BNS Section 85"),
    "ipc_120b": ("IPC Section 120B", "BNS Section 61(2)"),
    "bns_61": ("IPC Section 120B", "BNS Section 61(2)"),
    "ipc_34": ("IPC Section 34", "BNS Section 3(5)"),
    "bns_3": ("IPC Section 34", "BNS Section 3(5)"),
    "crpc_438": ("CrPC Section 438", "BNSS Section 482"),
    "bnss_482": ("CrPC Section 438", "BNSS Section 482"),
    "crpc_482": ("CrPC Section 482", "BNSS Section 528"),
    "bnss_528": ("CrPC Section 482", "BNSS Section 528"),
    "crpc_154": ("CrPC Section 154", "BNSS Section 173"),
    "bnss_173": ("CrPC Section 154", "BNSS Section 173"),
    "crpc_161": ("CrPC Section 161", "BNSS Section 180"),
    "bnss_180": ("CrPC Section 161", "BNSS Section 180"),
    "crpc_164": ("CrPC Section 164", "BNSS Section 183"),
    "bnss_183": ("CrPC Section 164", "BNSS Section 183"),
    "crpc_167": ("CrPC Section 167", "BNSS Section 187"),
    "bnss_187": ("CrPC Section 167", "BNSS Section 187"),
    "crpc_437": ("CrPC Section 437", "BNSS Section 480"),
    "bnss_480": ("CrPC Section 437", "BNSS Section 480"),
    "crpc_439": ("CrPC Section 439", "BNSS Section 483"),
    "bnss_483": ("CrPC Section 439", "BNSS Section 483"),
    "iea_65b": ("IEA Section 65B", "BSA Section 63"),
    "bsa_63": ("IEA Section 65B", "BSA Section 63"),
    "iea_27": ("IEA Section 27", "BSA Section 23"),
    "bsa_23": ("IEA Section 27", "BSA Section 23"),
}

def resolve_old_law_mapping(text: str) -> str | None:
    """Detect whether a legal provision reference has an equivalent old/new law counterpart."""
    if not text:
        return None
    clean_text = (
        text.replace(".", "")
        .lower()
        .replace("indian penal code", "ipc")
        .replace("code of criminal procedure", "crpc")
        .replace("indian evidence act", "iea")
    )

    patterns = [
        (r"\b(?:section|sec|s)?\s*420\b.*?\bipc\b|\bipc\b.*?\b(?:section|sec|s)?\s*420\b", "IPC Section 420 -> BNS Section 318"),
        (r"\b(?:section|sec|s)?\s*318\b.*?\bbns\b|\bbns\b.*?\b(?:section|sec|s)?\s*318\b", "IPC Section 420 -> BNS Section 318"),
        (r"\b(?:section|sec|s)?\s*302\b.*?\bipc\b|\bipc\b.*?\b(?:section|sec|s)?\s*302\b", "IPC Section 302 -> BNS Section 103(1)"),
        (r"\b(?:section|sec|s)?\s*103\b.*?\bbns\b|\bbns\b.*?\b(?:section|sec|s)?\s*103\b", "IPC Section 302 -> BNS Section 103(1)"),
        (r"\b(?:section|sec|s)?\s*307\b.*?\bipc\b|\bipc\b.*?\b(?:section|sec|s)?\s*307\b", "IPC Section 307 -> BNS Section 109"),
        (r"\b(?:section|sec|s)?\s*109\b.*?\bbns\b|\bbns\b.*?\b(?:section|sec|s)?\s*109\b", "IPC Section 307 -> BNS Section 109"),
        (r"\b(?:section|sec|s)?\s*376\b.*?\bipc\b|\bipc\b.*?\b(?:section|sec|s)?\s*376\b", "IPC Section 376 -> BNS Section 64"),
        (r"\b(?:section|sec|s)?\s*64\b.*?\bbns\b|\bbns\b.*?\b(?:section|sec|s)?\s*64\b", "IPC Section 376 -> BNS Section 64"),
        (r"\b(?:section|sec|s)?\s*498a\b.*?\bipc\b|\bipc\b.*?\b(?:section|sec|s)?\s*498a\b", "IPC Section 498A -> BNS Section 85"),
        (r"\b(?:section|sec|s)?\s*85\b.*?\bbns\b|\bbns\b.*?\b(?:section|sec|s)?\s*85\b", "IPC Section 498A -> BNS Section 85"),
        (r"\b(?:section|sec|s)?\s*406\b.*?\bipc\b|\bipc\b.*?\b(?:section|sec|s)?\s*406\b", "IPC Section 406 -> BNS Section 316"),
        (r"\b(?:section|sec|s)?\s*316\b.*?\bbns\b|\bbns\b.*?\b(?:section|sec|s)?\s*316\b", "IPC Section 406 -> BNS Section 316"),
        (r"\b(?:section|sec|s)?\s*438\b.*?\bcrpc\b|\bcrpc\b.*?\b(?:section|sec|s)?\s*438\b", "CrPC Section 438 -> BNSS Section 482"),
        (r"\b(?:section|sec|s)?\s*482\b.*?\bbnss\b|\bbnss\b.*?\b(?:section|sec|s)?\s*482\b", "CrPC Section 438 -> BNSS Section 482"),
        (r"\b(?:section|sec|s)?\s*482\b.*?\bcrpc\b|\bcrpc\b.*?\b(?:section|sec|s)?\s*482\b", "CrPC Section 482 -> BNSS Section 528"),
        (r"\b(?:section|sec|s)?\s*528\b.*?\bbnss\b|\bbnss\b.*?\b(?:section|sec|s)?\s*528\b", "CrPC Section 482 -> BNSS Section 528"),
        (r"\b(?:section|sec|s)?\s*154\b.*?\bcrpc\b|\bcrpc\b.*?\b(?:section|sec|s)?\s*154\b", "CrPC Section 154 -> BNSS Section 173"),
        (r"\b(?:section|sec|s)?\s*173\b.*?\bbnss\b|\bbnss\b.*?\b(?:section|sec|s)?\s*173\b", "CrPC Section 154 -> BNSS Section 173"),
        (r"\b(?:section|sec|s)?\s*161\b.*?\bcrpc\b|\bcrpc\b.*?\b(?:section|sec|s)?\s*161\b", "CrPC Section 161 -> BNSS Section 180"),
        (r"\b(?:section|sec|s)?\s*180\b.*?\bbnss\b|\bbnss\b.*?\b(?:section|sec|s)?\s*180\b", "CrPC Section 161 -> BNSS Section 180"),
        (r"\b(?:section|sec|s)?\s*164\b.*?\bcrpc\b|\bcrpc\b.*?\b(?:section|sec|s)?\s*164\b", "CrPC Section 164 -> BNSS Section 183"),
        (r"\b(?:section|sec|s)?\s*183\b.*?\bbnss\b|\bbnss\b.*?\b(?:section|sec|s)?\s*183\b", "CrPC Section 164 -> BNSS Section 183"),
        (r"\b(?:section|sec|s)?\s*167\b.*?\bcrpc\b|\bcrpc\b.*?\b(?:section|sec|s)?\s*167\b", "CrPC Section 167 -> BNSS Section 187"),
        (r"\b(?:section|sec|s)?\s*187\b.*?\bbnss\b|\bbnss\b.*?\b(?:section|sec|s)?\s*187\b", "CrPC Section 167 -> BNSS Section 187"),
        (r"\b(?:section|sec|s)?\s*437\b.*?\bcrpc\b|\bcrpc\b.*?\b(?:section|sec|s)?\s*437\b", "CrPC Section 437 -> BNSS Section 480"),
        (r"\b(?:section|sec|s)?\s*480\b.*?\bbnss\b|\bbnss\b.*?\b(?:section|sec|s)?\s*480\b", "CrPC Section 437 -> BNSS Section 480"),
        (r"\b(?:section|sec|s)?\s*439\b.*?\bcrpc\b|\bcrpc\b.*?\b(?:section|sec|s)?\s*439\b", "CrPC Section 439 -> BNSS Section 483"),
        (r"\b(?:section|sec|s)?\s*483\b.*?\bbnss\b|\bbnss\b.*?\b(?:section|sec|s)?\s*483\b", "CrPC Section 439 -> BNSS Section 483"),
        (r"\b(?:section|sec|s)?\s*65b\b.*?\b(?:iea|evidence)\b|\b(?:iea|evidence)\b.*?\b(?:section|sec|s)?\s*65b\b", "IEA Section 65B -> BSA Section 63"),
        (r"\b(?:section|sec|s)?\s*63\b.*?\bbsa\b|\bbsa\b.*?\b(?:section|sec|s)?\s*63\b", "IEA Section 65B -> BSA Section 63"),
        (r"\b(?:section|sec|s)?\s*27\b.*?\b(?:iea|evidence)\b|\b(?:iea|evidence)\b.*?\b(?:section|sec|s)?\s*27\b", "IEA Section 27 -> BSA Section 23"),
        (r"\b(?:section|sec|s)?\s*23\b.*?\bbsa\b|\bbsa\b.*?\b(?:section|sec|s)?\s*23\b", "IEA Section 27 -> BSA Section 23"),
    ]

    for pattern, mapping in patterns:
        if re.search(pattern, clean_text, re.IGNORECASE):
            return mapping

    if "420" in clean_text and ("cheating" in clean_text or "ipc" in clean_text or "bns" in clean_text):
        return "IPC Section 420 -> BNS Section 318"
    if "318" in clean_text and ("cheating" in clean_text or "bns" in clean_text):
        return "IPC Section 420 -> BNS Section 318"
    if "438" in clean_text and ("anticipatory" in clean_text or "bail" in clean_text or "crpc" in clean_text):
        return "CrPC Section 438 -> BNSS Section 482"
    if "482" in clean_text and ("anticipatory" in clean_text or "bnss" in clean_text):
        return "CrPC Section 438 -> BNSS Section 482"
    if "482" in clean_text and ("quash" in clean_text or "crpc" in clean_text or "inherent" in clean_text):
        return "CrPC Section 482 -> BNSS Section 528"
    if "528" in clean_text and ("quash" in clean_text or "bnss" in clean_text or "inherent" in clean_text):
        return "CrPC Section 482 -> BNSS Section 528"

    return None


class ECourtsClient:
    """Fetches real court cases, order texts, and statutory articles via eCourtsIndia API."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float = 12.0,
    ) -> None:
        self.base_url = (base_url or os.getenv("ECOURTS_API_BASE_URL", "https://ecourtsindia.com")).rstrip("/")
        self.api_key = os.getenv("ECOURTS_API_KEY", "") if api_key is None else api_key
        self.timeout = timeout

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
        }

    async def get_case_by_cnr(self, cnr: str) -> dict[str, Any] | None:
        """Fetch full case record and order list by 16-character CNR."""
        clean_cnr = cnr.strip().upper()
        if not clean_cnr:
            return None

        record_data: dict[str, Any] | None = None
        if self.is_configured:
            url = f"{self.base_url}/api/partner/case/{clean_cnr}"
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.get(url, headers=self._headers())
                    if resp.status_code == 200:
                        payload = resp.json()
                        record_data = payload.get("data") or payload
                    else:
                        logger.warning("eCourts CNR lookup %s returned %s", clean_cnr, resp.status_code)
            except Exception as exc:
                logger.warning("eCourts CNR lookup failed for %s: %s", clean_cnr, exc)

        if not record_data:
            return None

        order_text = record_data.get("order_text") or record_data.get("full_text") or ""
        official_url = clean_official_reference_url(
            f"https://services.ecourts.gov.in/ecourtindia_v2/?cnr={clean_cnr}"
        )
        record_data["full_text"] = order_text or None
        record_data["official_reference_url"] = official_url
        record_data["authority_type"] = "ecourts_order"
        record_data["old_law_mapping"] = resolve_old_law_mapping(str(record_data.get("case_title") or ""))
        return record_data

    async def search_cases(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        """Search Indian court cases and judgments matching the user's legal query."""
        if not query.strip():
            return []

        results: list[dict[str, Any]] = []
        if self.is_configured:
            url = f"{self.base_url}/api/partner/v2/search"
            params = {"q": query.strip(), "limit": limit}
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.get(url, params=params, headers=self._headers())
                    if resp.status_code == 200:
                        payload = resp.json()
                        data = payload.get("data") or payload
                        raw_cases = (data.get("results") or data.get("cases") or [])[:limit]
                        for c in raw_cases:
                            cnr_val = c.get("cnr", "")
                            raw_url = c.get("url") or (f"https://judgments.ecourts.gov.in/pdfsearch/?cnr={cnr_val}" if cnr_val else None)
                            court_name = c.get("court_name") or c.get("court") or ""
                            authority: Literal["supreme_court", "high_court", "ecourts_order"] = (
                                "supreme_court" if "supreme court" in court_name.lower()
                                else "high_court" if "high court" in court_name.lower()
                                else "ecourts_order"
                            )
                            official_ref = clean_official_reference_url(raw_url) or (
                                f"https://judgments.ecourts.gov.in/pdfsearch/?cnr={cnr_val}" if cnr_val else None
                            )
                            c_title = c.get("case_title") or c.get("title") or cnr_val
                            if not c_title:
                                continue
                            full_text = c.get("full_text") or c.get("order_text") or ""
                            results.append({
                                "cnr": cnr_val,
                                "title": c_title,
                                "court": court_name,
                                "judgment_date": c.get("judgment_date") or c.get("decision_date"),
                                "excerpt": c.get("excerpt") or str(full_text)[:500],
                                "full_text": full_text or None,
                                "official_reference_url": official_ref,
                                "authority_type": authority,
                                "old_law_mapping": resolve_old_law_mapping(f"{c_title} {full_text}"),
                            })
                        return results
                    logger.warning("eCourts v2 search returned %s", resp.status_code)
            except Exception as exc:
                logger.warning("eCourts v2 search failed: %s", exc)

        return results

    async def search_statutes_and_articles(self, query: str, limit: int = 4) -> list[dict[str, Any]]:
        """Fetch relevant Bare Acts, BNS/IPC provisions, and Constitution articles with full verbatim text."""
        if not query.strip():
            return []

        results: list[dict[str, Any]] = []
        if self.is_configured:
            url = f"{self.base_url}/api/partner/acts/search"
            params = {"q": query.strip(), "limit": limit}
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.get(url, params=params, headers=self._headers())
                    if resp.status_code == 200:
                        payload = resp.json()
                        data = payload.get("data") or payload
                        raw_provisions = (data.get("results") or data.get("provisions") or [])[:limit]
                        for act_item in raw_provisions:
                            act_title = act_item.get("act_name") or act_item.get("title") or ""
                            section_no = act_item.get("section") or act_item.get("provision") or ""
                            prov_text = act_item.get("text") or act_item.get("full_text") or ""
                            official_ref = clean_official_reference_url(act_item.get("official_reference_url") or act_item.get("url")) or "https://www.indiacode.nic.in/"
                            combined = f"{act_title} {section_no} {prov_text}"
                            results.append({
                                "title": f"{act_title} — {section_no}".strip(" —"),
                                "statute": act_title,
                                "provision": section_no,
                                "excerpt": str(prov_text)[:500],
                                "full_text": prov_text,
                                "source": "eCourts Statute Book",
                                "official_reference_url": official_ref,
                                "authority_type": "statute",
                                "old_law_mapping": resolve_old_law_mapping(combined),
                            })
                        if results:
                            return results
            except Exception as exc:
                logger.warning("eCourts statute search failed: %s", exc)

        return results
