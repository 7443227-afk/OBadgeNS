# OBadgeNS production deployment assumptions

This document records the operational assumptions for running OBadgeNS outside a local demo environment.

## Runtime model

- Run OBadgeNS behind a TLS-terminating reverse proxy such as Nginx, Caddy or a managed platform proxy.
- Expose only the public verification and Open Badges resources directly. Keep operator/admin routes behind FastAPI authentication and, when available, reverse-proxy authentication or network controls.
- Use one writable runtime data directory for generated assertions, baked PNGs and the SQLite registry. Do not commit this directory.
- Treat the SQLite registry as sensitive runtime data because it can contain administrative recipient names, emails, audit records and revocation metadata.

## Required production configuration

Set `OBNS_ENV=production` or `OBNS_ENV=prod` to enable strict startup validation.

Production startup intentionally fails when unsafe defaults are detected:

- `OBNS_AUTH_PASSWORD` must be changed from the development default and be at least 12 characters long.
- `OBNS_AUTH_SECRET` must be changed from the development default and be at least 32 characters long.
- `OBNS_SEARCH_PEPPER` must be changed from the development default and be at least 32 characters long.
- `OBNS_CORS_ORIGINS` must list explicit trusted origins; wildcard `*` is rejected in production.

Minimum recommended variables:

```text
OBNS_ENV=production
OBNS_BASE_URL=https://badges.example.com
OBNS_CORS_ORIGINS=https://badges.example.com,https://validator.openbadges.org
OBNS_AUTH_USERNAME=<operator-user>
OBNS_AUTH_PASSWORD=<strong-password>
OBNS_AUTH_SECRET=<random-32+-char-secret>
OBNS_SEARCH_PEPPER=<stable-random-32+-char-pepper>
OBNS_REGISTRY_DB=/app/data/registry.db
OBNS_EMBED_ADMIN_RECIPIENT=false
```

`OBNS_BASE_URL` is especially important: it is embedded in issued assertions, HostedBadge URLs and QR codes. Set it before issuing real credentials.

## HTTP clients and graceful shutdown

OBadgeNS creates one shared `httpx.AsyncClient` during FastAPI lifespan startup for outbound remote HostedBadge verification. It is configured with explicit timeouts, connection limits and redirects disabled. The client is closed during FastAPI graceful shutdown.

There are currently no background schedulers, worker threads or long-running internal tasks that require separate shutdown hooks. If future features add queues, periodic cleanup, metrics exporters or blockchain workers, they should be registered in the lifespan context and closed in the same `finally` path.

## Rate limiting and CORS

- In-memory rate limiting protects login, PNG upload and remote verification endpoints.
- For multi-instance deployments, add shared rate limiting at the reverse proxy, load balancer or edge layer because the in-memory limiter is per process.
- Development can use wildcard CORS for Open Badges validator compatibility. Production must configure trusted origins explicitly.

## Blockchain anchoring

Blockchain anchoring is optional. The default `mock` provider keeps the app self-contained.

For EVM anchoring:

- Install optional blockchain dependencies separately from `requirements-blockchain.txt`.
- Use a dedicated wallet with limited funds and permissions.
- Never commit private keys, seed phrases, private RPC URLs or deployment secrets.
- Prefer testnet/demo wallets for public demos.
- Only opaque credential hashes should be anchored on-chain, never personal data.

## Backups and retention

Back up the runtime data directory, especially the SQLite registry, according to your retention policy. Do not store backups in Git. If personal data is collected for administration, document retention and deletion procedures for GDPR-aligned operation.

## Health checks

- `GET /health` reports app status, version, uptime, database connectivity and runtime disk usage.
- `GET /health/ready` is suitable for readiness checks and returns HTTP 503 when the SQLite registry is unavailable.
