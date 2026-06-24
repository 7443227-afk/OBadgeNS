#!/usr/bin/env bash
# Wrapper de compatibilité : le lancement sécurisé passe par obns.sh,
# qui charge obns.env et démarre Uvicorn sur OBNS_HOST:OBNS_PORT.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "$SCRIPT_DIR/obns.sh" start