
import asyncio
import base64
import hashlib
import hmac
import logging
import os
import tempfile
import time
import unicodedata
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from backend.documents.validator import (
    ALLOWED_TYPES,
    validate_upload_file,
    validate_document_file,
)
from backend.core.config import get_settings

logger = logging.getLogger(__name__)


STORAGE_DIR = Path(__file__).resolve().parents[2] / "private_storage"
AVATARS_DIR = STORAGE_DIR / "avatars"
_ENCRYPTED_MAGIC = b"LCENC1\0"


def _encryption_keys() -> dict[bytes, bytes]:
    keys = {}
    settings = get_settings()
    for value in (settings.document_encryption_key, settings.document_encryption_key_previous):
        if not value:
            continue
        try:
            key = (
                bytes.fromhex(value)
                if len(value) == 64
                else base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
            )
        except (ValueError, TypeError) as exc:
            raise RuntimeError("Document encryption keys must be base64 or 64-character hex.") from exc
        if len(key) != 32:
            raise RuntimeError("Document encryption keys must decode to exactly 32 bytes.")
        keys[hashlib.sha256(key).digest()[:8]] = key
    return keys


def _encrypt(content: bytes, storage_name: str) -> bytes:
    settings = get_settings()
    if not settings.document_encryption_key:
        return content
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    keys = _encryption_keys()
    key_id = hashlib.sha256(
        bytes.fromhex(settings.document_encryption_key)
        if len(settings.document_encryption_key) == 64
        else base64.urlsafe_b64decode(
            settings.document_encryption_key
            + "=" * (-len(settings.document_encryption_key) % 4)
        )
    ).digest()[:8]
    key = keys[key_id]
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, content, storage_name.encode())
    return _ENCRYPTED_MAGIC + key_id + nonce + ciphertext


def _decrypt(content: bytes, storage_name: str) -> bytes:
    if not content.startswith(_ENCRYPTED_MAGIC):
        return content
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    key_id = content[len(_ENCRYPTED_MAGIC):len(_ENCRYPTED_MAGIC) + 8]
    nonce_start = len(_ENCRYPTED_MAGIC) + 8
    key = _encryption_keys().get(key_id)
    if key is None:
        raise RuntimeError("The key for this encrypted document is unavailable.")
    try:
        return AESGCM(key).decrypt(
            content[nonce_start:nonce_start + 12],
            content[nonce_start + 12:],
            storage_name.encode(),
        )
    except Exception as exc:
        raise RuntimeError("The encrypted document failed its integrity check.") from exc


def _encrypt_existing_file(path: Path) -> None:
    keys = _encryption_keys()
    if not keys or not path.is_file():
        return
    content = path.read_bytes()
    if content.startswith(_ENCRYPTED_MAGIC):
        key_id = content[len(_ENCRYPTED_MAGIC):len(_ENCRYPTED_MAGIC) + 8]
        if key_id == next(iter(keys)):
            return
        content = _decrypt(content, path.name)
    if not get_settings().document_encryption_key:
        return
    encoded = _encrypt(content, path.name)
    descriptor, temp_name = tempfile.mkstemp(dir=path.parent, prefix=".encrypt-")
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temp_name, 0o600)
        os.replace(temp_name, path)
    finally:
        Path(temp_name).unlink(missing_ok=True)


def read_document_bytes(storage_path: str | Path) -> bytes:
    """Read and lazily migrate a local or S3 document, returning its plaintext bytes."""
    path = get_document_local_path(storage_path)
    try:
        content = path.read_bytes()
        if content.startswith(_ENCRYPTED_MAGIC):
            return _decrypt(content, path.name)
        if path.parent != (STORAGE_DIR / ".decrypted"):
            _encrypt_existing_file(path)
        return content
    finally:
        if path.parent == (STORAGE_DIR / ".decrypted"):
            path.unlink(missing_ok=True)


def cleanup_decrypted_path(path: str | Path) -> None:
    resolved = Path(path)
    if resolved.parent == STORAGE_DIR / ".decrypted":
        try:
            resolved.unlink(missing_ok=True)
        except OSError as exc:
            logger.debug("Deferred decrypted temp cleanup for %s: %s", resolved.name, exc)


def _write_document(path: Path, content: bytes, *, encrypt: bool = True) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as destination:
        destination.write(_encrypt(content, path.name) if encrypt else content)


def _get_s3_client():
    """Create S3 client if boto3 and S3 credentials/endpoint are configured."""
    settings = get_settings()
    if getattr(settings, "storage_backend", "local") != "s3":
        return None
    try:
        import boto3
        session = boto3.session.Session()
        return session.client(
            "s3",
            endpoint_url=getattr(settings, "s3_endpoint_url", None),
            region_name=getattr(settings, "s3_region", "us-east-1"),
            aws_access_key_id=getattr(settings, "s3_access_key_id", None),
            aws_secret_access_key=getattr(settings, "s3_secret_access_key", None),
        )
    except Exception as exc:
        logger.warning("S3 client initialization failed (%s); falling back to local storage", exc)
        return None


def _write_decrypted_temp(plaintext: bytes, suffix: str) -> Path:
    cache_dir = STORAGE_DIR / ".decrypted"
    cache_dir.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(dir=cache_dir, suffix=suffix)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(plaintext)
    except Exception:
        Path(temp_name).unlink(missing_ok=True)
        raise
    return Path(temp_name)


def get_document_local_path(storage_path: str | Path) -> Path:
    """Resolve storage path to a local readable filesystem Path.
    
    If stored on S3/MinIO, downloads to local transient cache.
    """
    path_str = str(storage_path)
    if path_str.startswith("s3://"):
        parts = path_str[5:].split("/", 1)
        bucket = parts[0]
        key = parts[1] if len(parts) > 1 else ""
        cache_dir = STORAGE_DIR / ".cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        local_target = cache_dir / Path(key).name
        if not local_target.exists():
            s3 = _get_s3_client()
            if s3 is not None:
                s3.download_file(bucket, key, str(local_target))
            else:
                raise FileNotFoundError(f"Cannot retrieve S3 document without active S3 client: {storage_path}")
        target = local_target
    else:
        target = Path(storage_path)
    if target.is_file():
        content = target.read_bytes()
        if content.startswith(_ENCRYPTED_MAGIC):
            _encrypt_existing_file(target)
            content = target.read_bytes()
            return _write_decrypted_temp(_decrypt(content, target.name), target.suffix)
        if _encryption_keys() and get_settings().document_encryption_key:
            temp_path = _write_decrypted_temp(content, target.suffix)
            try:
                _encrypt_existing_file(target)
            except Exception:
                temp_path.unlink(missing_ok=True)
                raise
            return temp_path
    return target


def check_storage_containment(path: str | Path, base_dir: Path | None = None) -> Path:
    """Ensure path is strictly confined within the configured storage directory."""
    base = (base_dir or STORAGE_DIR).resolve()
    resolved = Path(path).resolve()
    if not (resolved == base or resolved.is_relative_to(base)):
        raise ValueError(f"Path {path} is outside safe storage root")
    return resolved


def delete_document_storage(storage_path: str | Path) -> None:
    """Delete a stored user document, confined to managed local or configured S3 storage."""
    value = str(storage_path)
    if value.startswith("s3://"):
        bucket, _, key = value[5:].partition("/")
        client = _get_s3_client()
        if not bucket or not key or client is None:
            raise RuntimeError("Configured S3 storage is unavailable")
        client.delete_object(Bucket=bucket, Key=key)
        return
    check_storage_containment(value, STORAGE_DIR).unlink(missing_ok=True)


def _safe_display_filename(filename: str | None) -> str:
    """Keep a readable basename without path separators or control chars."""
    basename = (filename or "document").replace("\\", "/").rsplit("/", 1)[-1]
    safe = "".join(char for char in basename if unicodedata.category(char)[0] != "C")
    safe = safe.strip().strip(".")[:255]
    return safe or "document"


@dataclass(frozen=True)
class StoredUpload:
    storage_name: str
    original_filename: str
    content_type: str
    size_bytes: int
    storage_path: Path


async def store_bytes(
    filename: str,
    content: bytes,
    *,
    content_type: str,
) -> StoredUpload:
    """Store a document body that was obtained outside an upload.

    The legal content explorer uses this when it brings a document back
    from a registered source. The file is written with the same rules
    the upload path uses and is validated by the same checks, so a
    document that arrived from a source is held to the same standard as
    one a user dragged into the application.
    """

    if not content:
        raise ValueError("The document is empty.")

    original_filename = _safe_display_filename(filename)

    extension = original_filename.rsplit(".", 1)[-1].lower() if "." in original_filename else ""

    if f".{extension}" not in ALLOWED_TYPES:
        raise ValueError("The document type is not supported.")

    extension = f".{extension}"
    expected_mime = ALLOWED_TYPES[extension]["mime"]
    if (content_type or "").split(";")[0].strip().lower() != expected_mime:
        raise ValueError("The document type does not match its content type.")
    max_size = get_settings().max_upload_size_mb * 1024 * 1024
    if len(content) > max_size:
        raise ValueError("The document exceeds the configured upload limit.")

    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    storage_name = f"{uuid.uuid4().hex}{extension}"
    storage_path = STORAGE_DIR / storage_name
    check_storage_containment(storage_path, STORAGE_DIR)

    descriptor, staging_name = tempfile.mkstemp(dir=STORAGE_DIR, suffix=extension, prefix="stage-")
    try:
        with os.fdopen(descriptor, "wb") as staging:
            staging.write(content)
        validate_document_file(staging_name, mime_type=content_type)
        _write_document(storage_path, content)
    except Exception:
        storage_path.unlink(missing_ok=True)
        raise
    finally:
        Path(staging_name).unlink(missing_ok=True)

    return StoredUpload(
        storage_name=storage_name,
        original_filename=original_filename,
        content_type=content_type or "application/octet-stream",
        size_bytes=len(content),
        storage_path=storage_path,
    )


async def store_upload(
    file: UploadFile,
    target_dir: Path | None = None,
    validated_info: tuple[str, int] | None = None,
) -> StoredUpload:
    if validated_info is not None:
        extension, size = validated_info
    else:
        extension, size = await validate_upload_file(file)

    dest_dir = target_dir or STORAGE_DIR
    dest_dir.mkdir(parents=True, exist_ok=True)

    storage_name = f"{uuid.uuid4().hex}{extension}"
    storage_path = dest_dir / storage_name
    check_storage_containment(storage_path, dest_dir)
    original_filename = _safe_display_filename(file.filename)

    try:
        content = await file.read(size + 1)
        if len(content) != size:
            raise ValueError("Stored file size does not match validated size")
        await asyncio.to_thread(
            _write_document, storage_path, content,
            encrypt=dest_dir.resolve() == STORAGE_DIR.resolve(),
        )

    except Exception:
        storage_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    return StoredUpload(
        storage_name=storage_name,
        original_filename=original_filename,
        content_type=file.content_type or "application/octet-stream",
        size_bytes=size,
        storage_path=storage_path,
    )


def generate_signed_download_token(
    case_id: str | uuid.UUID,
    document_id: str | uuid.UUID,
    user_id: str | uuid.UUID,
    ttl_seconds: int = 900,
) -> str:
    """Generate a tamper-proof HMAC-SHA256 signed download token."""
    expires_at = int(time.time()) + ttl_seconds
    payload_str = f"{case_id}:{document_id}:{user_id}:{expires_at}"
    secret = get_settings().jwt_secret_key.encode("utf-8")
    signature = hmac.new(secret, payload_str.encode("utf-8"), hashlib.sha256).hexdigest()
    raw = f"{payload_str}:{signature}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("utf-8")


def verify_signed_download_token(
    token: str,
    expected_case_id: str | uuid.UUID,
    expected_document_id: str | uuid.UUID,
) -> bool:
    """Verify validity, expiration, and cryptographic authenticity of a download token."""
    if not token or not isinstance(token, str):
        return False
    try:
        raw = base64.urlsafe_b64decode(token.strip().encode("utf-8")).decode("utf-8")
        parts = raw.split(":")
        if len(parts) != 5:
            return False
        case_id, document_id, user_id, expires_at_str, signature = parts
        if str(case_id).strip() != str(expected_case_id).strip():
            return False
        if str(document_id).strip() != str(expected_document_id).strip():
            return False
        if int(expires_at_str) < int(time.time()):
            return False
        payload_str = f"{case_id}:{document_id}:{user_id}:{expires_at_str}"
        secret = get_settings().jwt_secret_key.encode("utf-8")
        expected_sig = hmac.new(secret, payload_str.encode("utf-8"), hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature, expected_sig)
    except Exception:
        return False


def _resolved_dir() -> Path:
    d = STORAGE_DIR / "resolved_legal"
    d.mkdir(parents=True, exist_ok=True)
    return d


def store_resolved_document_bytes(
    doc_key: str,
    extension: str,
    content: bytes,
    content_type: str = "application/pdf",
) -> str:
    """Persist original downloaded legal document bytes locally or in Supabase Storage when configured."""
    if not content:
        raise ValueError("Resolved document content is empty.")
    safe_key = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in doc_key)[:120] or uuid.uuid4().hex
    ext = extension if extension.startswith(".") else f".{extension}"
    if ext.lower() not in {".pdf", ".html", ".htm", ".txt"}:
        ext = ".bin"

    settings = get_settings()
    supabase_url = (getattr(settings, "supabase_url", None) or "").rstrip("/")
    service_key = getattr(settings, "supabase_service_role_key", None) or ""
    bucket = getattr(settings, "s3_bucket_name", None) or "legalcase-documents"
    if supabase_url and service_key and getattr(settings, "storage_backend", "local") == "supabase":
        try:
            import httpx
            object_key = f"resolved_legal/{safe_key}{ext}"
            resp = httpx.post(
                f"{supabase_url}/storage/v1/object/{bucket}/{object_key}",
                headers={
                    "Authorization": f"Bearer {service_key}",
                    "apikey": service_key,
                    "Content-Type": content_type,
                    "x-upsert": "true",
                },
                content=content,
                timeout=30,
            )
            if resp.status_code < 300:
                return f"supabase://{bucket}/{object_key}"
            logger.warning("Supabase Storage upload returned %s; using local storage fallback.", resp.status_code)
        except Exception as exc:
            logger.warning("Supabase Storage upload failed (%s); using local storage fallback.", type(exc).__name__)

    target = _resolved_dir() / f"{safe_key}{ext}"
    check_storage_containment(target, STORAGE_DIR)
    descriptor, temp_name = tempfile.mkstemp(dir=target.parent, prefix=".resolved-")
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
        os.replace(temp_name, target)
    finally:
        Path(temp_name).unlink(missing_ok=True)
    return str(target)


def read_resolved_document_bytes(storage_path: str) -> bytes:
    """Read raw bytes of a resolved public/library document from Supabase Storage or local storage."""
    if storage_path.startswith("supabase://"):
        bucket, _, key = storage_path[len("supabase://"):].partition("/")
        settings = get_settings()
        supabase_url = (getattr(settings, "supabase_url", None) or "").rstrip("/")
        service_key = getattr(settings, "supabase_service_role_key", None) or ""
        if not supabase_url or not service_key:
            raise FileNotFoundError("Supabase Storage credentials are unavailable.")
        import httpx
        resp = httpx.get(
            f"{supabase_url}/storage/v1/object/{bucket}/{key}",
            headers={"Authorization": f"Bearer {service_key}", "apikey": service_key},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.content
    resolved = check_storage_containment(storage_path, STORAGE_DIR)
    if not resolved.is_file():
        raise FileNotFoundError("Resolved document file not found in storage.")
    return read_document_bytes(resolved)

