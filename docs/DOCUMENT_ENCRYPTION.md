# Case document encryption

Local case documents are stored with AES-256-GCM when `DOCUMENT_ENCRYPTION_KEY` is configured. The key must decode from URL-safe base64 (or 64-character hex) to exactly 32 bytes. Production startup rejects a missing key. The key is never stored with document bytes; configure it through the host's secret environment or secret manager.

Set a random key in the deployment secret store. Keep a protected backup: losing the key makes encrypted documents unrecoverable. Existing plaintext documents are encrypted atomically when next read or processed. New uploads are encrypted before they are written to their final path. Avatars remain separate from case-document encryption.

For rotation, set the new key as `DOCUMENT_ENCRYPTION_KEY` and the current key as `DOCUMENT_ENCRYPTION_KEY_PREVIOUS`. Reads re-encrypt documents with the current key. Keep the previous key configured until the storage has been backed up and every document has been accessed or explicitly migrated; then remove it. Rotate the KodeKey API credential separately in its provider dashboard—moving a credential out of `.env` does not revoke it.

Plaintext processing files are created only in `private_storage/.decrypted` and removed when processing or file delivery completes. Restrict access to the storage volume and protect backups as sensitive case data.
