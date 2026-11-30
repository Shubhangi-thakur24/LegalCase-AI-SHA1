#!/bin/sh
# Generate self-signed SSL certificate for local / staging HTTPS testing
set -e

CERT_DIR="$(dirname "$0")/ssl"
mkdir -p "$CERT_DIR"

if [ ! -f "$CERT_DIR/legalcase.crt" ] || [ ! -f "$CERT_DIR/legalcase.key" ]; then
    echo "[LegalCase AI] Generating self-signed SSL certificates in $CERT_DIR..."
    openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
        -keyout "$CERT_DIR/legalcase.key" \
        -out "$CERT_DIR/legalcase.crt" \
        -subj "/C=IN/ST=Delhi/L=New Delhi/O=LegalCase AI/OU=Security/CN=localhost"
    chmod 600 "$CERT_DIR/legalcase.key"
    chmod 644 "$CERT_DIR/legalcase.crt"
    echo "[LegalCase AI] SSL certificates generated successfully."
else
    echo "[LegalCase AI] SSL certificates already exist in $CERT_DIR."
fi
