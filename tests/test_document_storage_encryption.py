import base64
from types import SimpleNamespace

import pytest

from backend.documents import storage


def test_document_encryption_round_trip_and_authentication(monkeypatch):
    key = base64.urlsafe_b64encode(bytes(range(32))).decode()
    monkeypatch.setattr(storage, "get_settings", lambda: SimpleNamespace(
        document_encryption_key=key, document_encryption_key_previous=None
    ))

    encrypted = storage._encrypt(b"case evidence", "document.pdf")

    assert encrypted != b"case evidence"
    assert storage._decrypt(encrypted, "document.pdf") == b"case evidence"
    with pytest.raises(RuntimeError, match="integrity check"):
        storage._decrypt(encrypted, "other.pdf")


def test_legacy_plaintext_is_lazily_migrated(monkeypatch, tmp_path):
    key = base64.urlsafe_b64encode(bytes(reversed(range(32)))).decode()
    monkeypatch.setattr(storage, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(storage, "get_settings", lambda: SimpleNamespace(
        document_encryption_key=key, document_encryption_key_previous=None
    ))
    document = tmp_path / "legacy.txt"
    document.write_bytes(b"legacy case record")

    assert storage.read_document_bytes(document) == b"legacy case record"
    assert document.read_bytes().startswith(storage._ENCRYPTED_MAGIC)
