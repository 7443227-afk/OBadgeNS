#!/usr/bin/env sh
set -eu

mkdir -p /app/data/issued /app/data/baked /app/data/backgrounds

# Seed runtime data only on first start. Existing files in /app/data are never
# overwritten, so upgrades do not destroy local templates or issued badges.
if [ -d /app/seed-data ]; then
  find /app/seed-data -maxdepth 1 -type f | while IFS= read -r source_file; do
    target_file="/app/data/$(basename "$source_file")"
    if [ ! -e "$target_file" ]; then
      cp "$source_file" "$target_file"
    fi
  done
fi

export OBNS_HOST="${OBNS_HOST:-0.0.0.0}"
export OBNS_PORT="${OBNS_PORT:-8000}"
export OBNS_REGISTRY_DB="${OBNS_REGISTRY_DB:-/app/data/registry.db}"

exec "$@"