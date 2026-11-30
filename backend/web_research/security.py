"""URL and network security for live web research.

Blocks server-side request forgery, private/loopback/link-local/metadata
addresses, and enforces host allowlists, timeouts, size limits, and
content-type checks.
"""

from __future__ import annotations

import ipaddress
import re
import socket
import time
from typing import Optional
from urllib.parse import urlparse

import httpx

# Private, loopback, link-local, and cloud metadata ranges that must never
# be reached by the public web research connectors.
_BLOCKED_NETWORKS = (
    ipaddress.ip_network("0.0.0.0/8"),          # current network / broadcast
    ipaddress.ip_network("127.0.0.0/8"),        # loopback
    ipaddress.ip_network("10.0.0.0/8"),         # private
    ipaddress.ip_network("172.16.0.0/12"),      # private
    ipaddress.ip_network("192.168.0.0/16"),     # private
    ipaddress.ip_network("100.64.0.0/10"),      # carrier-grade NAT
    ipaddress.ip_network("169.254.0.0/16"),     # link-local
    ipaddress.ip_network("169.254.169.254/32"), # cloud metadata
    ipaddress.ip_network("192.0.0.0/24"),       # IETF assignments
    ipaddress.ip_network("198.18.0.0/15"),      # benchmarking
    ipaddress.ip_network("224.0.0.0/4"),        # multicast
    ipaddress.ip_network("240.0.0.0/4"),        # reserved
    ipaddress.ip_network("::/128"),            # IPv6 unspecified
    ipaddress.ip_network("::1/128"),            # IPv6 loopback
    ipaddress.ip_network("::ffff:0:0/96"),      # IPv4-mapped IPv6
    ipaddress.ip_network("fc00::/7"),           # IPv6 unique local
    ipaddress.ip_network("fe80::/10"),          # IPv6 link-local
)

OFFICIAL_GOV_DOMAINS = frozenset({
    "indiacode.gov.in",
    "indiacode.nic.in",
    "egazette.gov.in",
    "legislative.gov.in",
    "lawcommissionofindia.nic.in",
    "doj.gov.in",
    "cdnbbsr.s3waas.gov.in",
    "sci.gov.in",
    "delhihighcourt.nic.in",
    "bombayhighcourt.nic.in",
    "calcuttahighcourt.gov.in",
    "hcmadras.tn.gov.in",
    "highcourtchd.gov.in",
    "mphc.gov.in",
    "karnatakajudiciary.kar.nic.in",
    "gujarathighcourt.nic.in",
    "allahabadhighcourt.in",
    "highcourtofkerala.nic.in",
    "patnahighcourt.gov.in",
    "hcraj.nic.in",
    "judgments.ecourts.gov.in",
    "ecourts.gov.in",
    "services.ecourts.gov.in",
    "nclt.gov.in",
    "itat.gov.in",
    "sebi.gov.in",
    "rbi.org.in",
    "nls.ac.in",
    "ili.ac.in",
})


def is_official_gov_host(host: str | None) -> bool:
    """Return True when the host belongs to an allowlisted official Indian government/judiciary domain."""
    if not host or not isinstance(host, str):
        return False
    host_clean = host.strip().lower()
    for domain in OFFICIAL_GOV_DOMAINS:
        if host_clean == domain or host_clean.endswith("." + domain):
            return True
    return False


def clean_official_reference_url(url: str | None) -> str | None:
    """Return canonical URL if it belongs to an official government domain; strip third-party/commercial URLs."""
    if not url or not isinstance(url, str):
        return None
    url_clean = url.strip()
    if not url_clean:
        return None
    try:
        parsed = urlparse(url_clean)
        hostname = (parsed.hostname or "").lower()
        query = parsed.query.lower()
        document_query = any(token in query for token in ("cnr=", "document=", "docid=", "id="))
        document_path = parsed.path.strip("/")
        if (
            parsed.scheme in ("http", "https")
            and is_official_gov_host(hostname)
            and (document_path or document_query)
        ):
            return url_clean
    except Exception:
        pass
    return None

_DEFAULT_TIMEOUT_SECONDS = 15
_DEFAULT_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
_ALLOWED_CONTENT_TYPES = (
    "text/html",
    "application/json",
    "text/plain",
    "application/xhtml+xml",
)

STANDARD_BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,hi;q=0.8",
    "Sec-Ch-Ua": '"Chromium";v="128", "Not;A=Brand";v="24", "Google Chrome";v="128"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
}


class SecurityError(Exception):
    """Raised when a URL or request fails a security check."""


def is_blocked_host(host: str) -> bool:
    """Return True when the host resolves to a blocked network address."""

    try:
        ip = ipaddress.ip_address(host)
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if (
            not ip.is_global
            or ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            return True
        for blocked in _BLOCKED_NETWORKS:
            if ip in blocked:
                return True
        return False
    except ValueError:
        pass

    host_lower = host.lower()
    if host_lower == "localhost" or host_lower.endswith((".local", ".internal", ".lan")):
        return True

    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False

    for info in infos:
        sockaddr = info[4]
        if sockaddr is None:
            continue
        address = sockaddr[0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            continue

        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped

        if (
            not ip.is_global
            or ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            return True

        for blocked in _BLOCKED_NETWORKS:
            if ip in blocked:
                return True
    return False


def validate_url(
    url: str,
    *,
    allowed_hosts: Optional[set[str]] = None,
    require_https: bool = True,
) -> str:
    """Validate a URL and return it when safe, otherwise raise SecurityError."""

    if not isinstance(url, str) or not url.strip():
        raise SecurityError("URL must not be empty.")

    try:
        parsed = urlparse(url.strip())
    except ValueError as exc:  # noqa: BLE001
        raise SecurityError(f"Invalid URL: {exc}") from exc

    if parsed.scheme not in ("http", "https"):
        raise SecurityError(f"Unsupported scheme: {parsed.scheme or 'none'}")

    if require_https and parsed.scheme != "https":
        raise SecurityError("Only HTTPS URLs are permitted.")

    if not parsed.hostname:
        raise SecurityError("URL must include a hostname.")

    if allowed_hosts is not None and parsed.hostname.lower() not in {
        h.lower() for h in allowed_hosts
    }:
        raise SecurityError(
            f"Host '{parsed.hostname}' is not on the allowlist."
        )

    if is_blocked_host(parsed.hostname):
        raise SecurityError(
            f"Host '{parsed.hostname}' resolves to a blocked network."
        )

    # Reject obvious path-traversal attempts.
    if ".." in parsed.path:
        raise SecurityError("URL path must not contain traversal segments.")

    return url.strip()


def default_timeout_seconds() -> int:
    """Return the default request timeout."""

    return _DEFAULT_TIMEOUT_SECONDS


def default_max_bytes() -> int:
    """Return the default maximum response body size."""

    return _DEFAULT_MAX_BYTES


def is_allowed_content_type(content_type: Optional[str]) -> bool:
    """Return True when a response content type may be read."""

    if not content_type:
        return False
    media_type = content_type.split(";", 1)[0].strip().lower()
    return any(media_type == t or media_type.endswith(";" + t) for t in _ALLOWED_CONTENT_TYPES) or media_type in _ALLOWED_CONTENT_TYPES


MAX_REDIRECTS = 5


async def safe_fetch(
    url: str,
    *,
    client: httpx.AsyncClient,
    allowed_hosts: Optional[set[str]] = None,
    timeout_seconds: Optional[int] = None,
    max_bytes: Optional[int] = None,
    max_redirects: int = MAX_REDIRECTS,
) -> httpx.Response:
    """Perform a security-checked GET request with fail-closed per-hop redirect validation."""

    current_url = validate_url(url, allowed_hosts=allowed_hosts)
    timeout = httpx.Timeout(timeout_seconds or _DEFAULT_TIMEOUT_SECONDS)
    limit = max_bytes or _DEFAULT_MAX_BYTES
    redirects_followed = 0

    while True:
        response = await client.get(
            current_url,
            timeout=timeout,
            headers=STANDARD_BROWSER_HEADERS,
            follow_redirects=False,
        )
        if response.status_code in (301, 302, 303, 307, 308):
            redirects_followed += 1
            if redirects_followed > max_redirects:
                raise SecurityError(f"Exceeded maximum redirects ({max_redirects}).")

            location = response.headers.get("location")
            if not location:
                raise SecurityError("Redirect response missing Location header.")

            from urllib.parse import urljoin
            next_url = urljoin(current_url, location)

            # Strictly re-validate target hostname, protocol, and IP against SSRF blocklist before next hop
            current_url = validate_url(next_url, allowed_hosts=allowed_hosts)
            continue

        content_type = response.headers.get("content-type", "")
        if not is_allowed_content_type(content_type):
            raise SecurityError(
                f"Disallowed content type: {content_type}"
            )

        content_length = response.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > limit:
                    raise SecurityError("Response exceeds size limit.")
            except ValueError:
                pass

        if hasattr(response, "content") and response.content is not None and len(response.content) > limit:
            raise SecurityError("Response exceeds size limit.")

        return response
