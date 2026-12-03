"""Tests for web research security: SSRF protection and URL validation."""

from __future__ import annotations

import pytest

from backend.web_research.security import is_blocked_host, validate_url, SecurityError


def test_validate_https_url_passes():
    url = validate_url("https://indiacode.nic.in/act/123")
    assert url == "https://indiacode.nic.in/act/123"


def test_validate_http_url_rejected():
    with pytest.raises(SecurityError):
        validate_url("http://indiacode.nic.in/act/123")


def test_validate_private_ip_blocked():
    with pytest.raises(SecurityError):
        validate_url("https://10.0.0.1/secret")


def test_validate_loopback_blocked():
    with pytest.raises(SecurityError):
        validate_url("https://127.0.0.1/admin")


def test_validate_link_local_blocked():
    with pytest.raises(SecurityError):
        validate_url("https://169.254.169.254/metadata")


def test_validate_cloud_metadata_blocked():
    with pytest.raises(SecurityError):
        validate_url("https://169.254.169.254/latest/meta-data/")


def test_validate_path_traversal_blocked():
    with pytest.raises(SecurityError):
        validate_url("https://indiacode.nic.in/../../etc/passwd")


def test_validate_empty_url_rejected():
    with pytest.raises(SecurityError):
        validate_url("")


def test_validate_host_allowlist():
    with pytest.raises(SecurityError):
        validate_url("https://evil.example.com", allowed_hosts={"indiacode.nic.in"})

    url = validate_url(
        "https://indiacode.nic.in/act", allowed_hosts={"indiacode.nic.in"}
    )
    assert url == "https://indiacode.nic.in/act"


def test_is_blocked_host_private():
    assert is_blocked_host("10.0.0.1") is True


def test_is_blocked_host_loopback():
    assert is_blocked_host("127.0.0.1") is True


def test_is_blocked_host_public():
    assert is_blocked_host("indiacode.nic.in") is False
