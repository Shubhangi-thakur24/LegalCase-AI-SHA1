"""Cloud storage model loader for legal NER.

Supports downloading model weights from AWS S3, Google Cloud Storage, and Azure Blob Storage.
Caches downloaded models locally for subsequent loads.
"""

import os
import logging
import hashlib
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# Optional imports - only required when using cloud storage
try:
    import boto3
    from botocore.exceptions import ClientError, NoCredentialsError
    HAS_BOTO3 = True
except ImportError:
    HAS_BOTO3 = False

try:
    from google.cloud import storage as gcs
    from google.api_core.exceptions import GoogleAPICallError
    HAS_GCS = True
except ImportError:
    HAS_GCS = False

try:
    from azure.storage.blob import BlobServiceClient
    from azure.core.exceptions import AzureError
    HAS_AZURE = True
except ImportError:
    HAS_AZURE = False


class CloudStorageError(RuntimeError):
    """Raised when cloud storage operations fail."""
    pass


class CloudModelLoader:
    """Download and cache model weights from cloud storage providers."""

    SUPPORTED_PROVIDERS = ("s3", "gcs", "azure")

    def __init__(
        self,
        cache_dir: str | Path | None = None,
        provider: Literal["s3", "gcs", "azure"] | None = None,
    ) -> None:
        """Initialize the cloud model loader.

        Args:
            cache_dir: Local directory to cache downloaded models.
                       Defaults to ~/.cache/legalcase-ai/ner_models
            provider: Cloud provider to use. If None, infers from URI scheme.
        """
        legacy_cache = Path.home() / ".cache" / "kanoondrishti" / "ner_models"
        default_cache = (
            legacy_cache
            if legacy_cache.exists()
            else Path.home() / ".cache" / "legalcase-ai" / "ner_models"
        )
        self.cache_dir = Path(cache_dir or default_cache)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.provider = provider

    def _infer_provider(self, uri: str) -> Literal["s3", "gcs", "azure"]:
        """Infer cloud provider from URI scheme."""
        parsed = urlparse(uri)
        scheme = parsed.scheme.lower()
        if scheme in ("s3", "s3a", "s3n"):
            return "s3"
        elif scheme in ("gs", "gcs"):
            return "gcs"
        elif scheme in ("az", "azure", "blob"):
            return "azure"
        else:
            raise ValueError(
                f"Cannot infer cloud provider from URI: {uri}. "
                f"Supported schemes: s3://, gs://, az://"
            )

    def _get_cache_path(self, uri: str) -> Path:
        """Generate deterministic cache path from URI."""
        uri_hash = hashlib.sha256(uri.encode()).hexdigest()[:16]
        parsed = urlparse(uri)
        # Use bucket/container name for readability
        bucket = parsed.netloc.replace(".", "_")
        return self.cache_dir / f"{bucket}_{uri_hash}"

    def _is_cached_valid(self, cache_path: Path) -> bool:
        """Check if cached model is complete and valid."""
        if not cache_path.is_dir():
            return False
        present = {f.name for f in cache_path.iterdir() if f.is_file()}
        has_config = "config.json" in present
        has_tokenizer = "tokenizer.json" in present or "tokenizer_config.json" in present
        has_weights = "model.safetensors" in present or "pytorch_model.bin" in present
        return has_config and has_tokenizer and has_weights

    def _safe_dest_file(self, dest: Path, rel_path: str) -> Path:
        dest_root = dest.resolve()
        target = (dest_root / rel_path).resolve()
        if not target.is_relative_to(dest_root):
            raise CloudStorageError(f"Malicious path in cloud archive: {rel_path}")
        return target

    def download_model(self, uri: str) -> Path:
        """Download model from cloud storage to local cache.

        Args:
            uri: Cloud storage URI (s3://bucket/path, gs://bucket/path, az://container/path)

        Returns:
            Path to cached model directory.

        Raises:
            CloudStorageError: If download fails or provider not available.
        """
        provider = self.provider or self._infer_provider(uri)
        cache_path = self._get_cache_path(uri)

        if self._is_cached_valid(cache_path):
            logger.info(f"Using cached model from {cache_path}")
            return cache_path

        logger.info(f"Downloading model from {uri} to {cache_path}")

        if provider == "s3":
            self._download_from_s3(uri, cache_path)
        elif provider == "gcs":
            self._download_from_gcs(uri, cache_path)
        elif provider == "azure":
            self._download_from_azure(uri, cache_path)
        else:
            raise CloudStorageError(f"Unsupported provider: {provider}")

        if not self._is_cached_valid(cache_path):
            raise CloudStorageError(f"Downloaded model incomplete at {cache_path}")

        logger.info(f"Model downloaded and cached at {cache_path}")
        return cache_path

    def _download_from_s3(self, uri: str, dest: Path) -> None:
        if not HAS_BOTO3:
            raise CloudStorageError(
                "boto3 not installed. Install with: pip install boto3"
            )

        parsed = urlparse(uri)
        bucket = parsed.netloc
        prefix = parsed.path.lstrip("/")

        s3 = boto3.client("s3")
        dest.mkdir(parents=True, exist_ok=True)

        try:
            paginator = s3.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
                for obj in page.get("Contents", []):
                    key = obj["Key"]
                    rel_path = key[len(prefix):].lstrip("/")
                    if not rel_path:
                        continue
                    local_file = self._safe_dest_file(dest, rel_path)
                    local_file.parent.mkdir(parents=True, exist_ok=True)
                    s3.download_file(bucket, key, str(local_file))
                    logger.debug(f"Downloaded {key} -> {local_file}")

        except NoCredentialsError as exc:
            raise CloudStorageError("AWS credentials not configured") from exc
        except ClientError as exc:
            raise CloudStorageError(f"S3 download failed: {exc}") from exc

    def _download_from_gcs(self, uri: str, dest: Path) -> None:
        if not HAS_GCS:
            raise CloudStorageError(
                "google-cloud-storage not installed. Install with: pip install google-cloud-storage"
            )

        parsed = urlparse(uri)
        bucket_name = parsed.netloc
        prefix = parsed.path.lstrip("/")

        client = gcs.Client()
        bucket = client.bucket(bucket_name)
        dest.mkdir(parents=True, exist_ok=True)

        try:
            blobs = bucket.list_blobs(prefix=prefix)
            for blob in blobs:
                rel_path = blob.name[len(prefix):].lstrip("/")
                if not rel_path:
                    continue
                local_file = self._safe_dest_file(dest, rel_path)
                local_file.parent.mkdir(parents=True, exist_ok=True)
                blob.download_to_filename(str(local_file))
                logger.debug(f"Downloaded {blob.name} -> {local_file}")

        except GoogleAPICallError as exc:
            raise CloudStorageError(f"GCS download failed: {exc}") from exc

    def _download_from_azure(self, uri: str, dest: Path) -> None:
        if not HAS_AZURE:
            raise CloudStorageError(
                "azure-storage-blob not installed. Install with: pip install azure-storage-blob"
            )

        # URI format: az://container/path or azure://account.blob.core.windows.net/container/path
        parsed = urlparse(uri)

        if parsed.scheme in ("az", "azure"):
            # az://container/path
            container = parsed.netloc
            prefix = parsed.path.lstrip("/")
            account_url = os.getenv("AZURE_STORAGE_ACCOUNT_URL")
            if not account_url:
                raise CloudStorageError(
                    "AZURE_STORAGE_ACCOUNT_URL environment variable not set"
                )
        else:
            # azure://account.blob.core.windows.net/container/path
            account_url = f"https://{parsed.netloc}"
            path_parts = parsed.path.lstrip("/").split("/", 1)
            container = path_parts[0]
            prefix = path_parts[1] if len(path_parts) > 1 else ""

        connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
        if not connection_string:
            raise CloudStorageError(
                "AZURE_STORAGE_CONNECTION_STRING environment variable not set"
            )

        blob_service = BlobServiceClient.from_connection_string(connection_string)
        container_client = blob_service.get_container_client(container)
        dest.mkdir(parents=True, exist_ok=True)

        try:
            blobs = container_client.list_blobs(name_starts_with=prefix)
            for blob in blobs:
                rel_path = blob.name[len(prefix):].lstrip("/")
                if not rel_path:
                    continue
                local_file = self._safe_dest_file(dest, rel_path)
                local_file.parent.mkdir(parents=True, exist_ok=True)
                with open(local_file, "wb") as f:
                    downloader = container_client.download_blob(blob.name)
                    f.write(downloader.readall())
                logger.debug(f"Downloaded {blob.name} -> {local_file}")

        except AzureError as exc:
            raise CloudStorageError(f"Azure download failed: {exc}") from exc


def load_model_from_cloud(
    uri: str,
    cache_dir: str | Path | None = None,
    provider: Literal["s3", "gcs", "azure"] | None = None,
) -> Path:
    """Convenience function to download and return local model path.

    Args:
        uri: Cloud storage URI (s3://bucket/path, gs://bucket/path, az://container/path)
        cache_dir: Optional custom cache directory
        provider: Optional explicit provider override

    Returns:
        Path to local cached model directory, ready for AutoModel.from_pretrained()

    Example:
        >>> model_path = load_model_from_cloud("s3://my-bucket/legal-ner-model")
        >>> model = AutoModelForTokenClassification.from_pretrained(model_path)
    """
    loader = CloudModelLoader(cache_dir=cache_dir, provider=provider)
    return loader.download_model(uri)
