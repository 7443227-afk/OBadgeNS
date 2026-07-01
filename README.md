# OBadgeNS — Open Badges issuer, verifier and optional blockchain anchor

OBadgeNS is a FastAPI-based **Open Badges 2.0** issuer and verifier with baked PNG credentials, QR verification, local deterministic proofs, revocation support and optional EVM anchoring.

The project is designed as a pragmatic Web2/Web3 credential workflow: operators can issue and manage badges through an authenticated console, while recipients and verifiers can validate HostedBadge assertions, baked PNGs, QR pages and opaque blockchain hashes without exposing personal data on-chain.

## Why it matters

OBadgeNS demonstrates three production-oriented capabilities:

1. Building a real FastAPI product, not only a demo script.
2. Understanding Open Badges, verification, privacy and operational constraints.
3. Connecting Web2 credential workflows with optional blockchain anchoring in a pragmatic way.

## Features

- Open Badges 2.0 assertion issuance (`POST /issue`).
- Baked PNG badge issuance (`POST /issue-baked`) using the `openbadges` PNG chunk.
- Visible QR code on PNG badges, pointing to a public mobile verification page.
- Operator badge template builder: schemas, dynamic text, PNG background, configurable QR, preview, edit and duplication.
- Template-based issuance (`POST /badge-constructor/templates/{template_id}/issue-baked`).
- CSV/XLSX batch issuance: preview, controlled partial issuance, ZIP archive, CSV report and SQLite history.
- Admin verification desk (`GET /verify-desk`) for PNG inspection and related credential lookup.
- Public verification by ID, QR, human-readable page, HostedBadge assertion or PNG upload.
- Local SQLite registry for administration, search, proofs, revocation, audit trail and anchoring.
- Deterministic local proof: canonicalization, SHA-256 hash and `credential_proofs` registry table.
- Local revocation and optional blockchain revocation.
- Optional blockchain anchoring through `mock` or `evm` providers and Hardhat contracts in `blockchain/`.
- FastAPI cookie-based operator authentication, compatible with Nginx `auth_request` in production.
- Privacy-by-default policy: the full email address is not embedded in the public assertion or baked PNG by default.

## 5-minute quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp obns.env.example obns.env
./obns.sh start
```

Then open the local FastAPI app, usually at `http://127.0.0.1:8000`.

Useful local commands:

```bash
./obns.sh status
./obns.sh logs
./obns.sh stop
```

## Architecture

```text
Operator UI → FastAPI → SQLite registry
      │           │
      │           ├─ Open Badges JSON / baked PNG
      │           ├─ QR verification pages
      │           └─ optional EVM anchoring
      │
Public verifier → HostedBadge / PNG upload / QR page
```

## Security and privacy

- Never commit `.env`, `obns.env`, `runtime-data/`, generated assertions, baked PNGs, SQLite registry databases, TLS certificates, logs or backups.
- Generate strong values for `OBNS_AUTH_PASSWORD`, `OBNS_AUTH_SECRET` and `OBNS_SEARCH_PEPPER`.
- Admin/operator routes require FastAPI authentication and can also be protected by Nginx `auth_request`.
- By default, the full recipient email is not written to the public assertion or baked PNG (`OBNS_EMBED_ADMIN_RECIPIENT=false`).
- The local SQLite registry may contain administrative personal data and must be treated as sensitive runtime data.
- Remote HostedBadge verification applies SSRF protection before outbound HTTP requests.
- Optional EVM anchoring stores only opaque credential hashes on-chain, not personal data.

## Screenshots

Screenshots/GIFs are planned for the portfolio packaging phase:

- admin console;
- badge constructor;
- QR verification page;
- blockchain/proof section.

## License

Apache License 2.0. See [`LICENSE`](LICENSE).

## Project structure

```text
OBadgeNS/
├── app/                         # Application FastAPI
│   ├── main.py                  # FastAPI app setup, public/admin APIs, HostedBadge
│   ├── issuer.py                # Émission d'assertions et PNG baked
│   ├── verifier.py              # JSON/PNG verification
│   ├── baker.py                 # OpenBadges PNG chunk injection/extraction
│   ├── database.py              # SQLite registry and local schema
│   ├── proofs/                  # Proofs, audit, revocation, anchoring
│   └── routes/badge_constructor # Constructor and batch issuance
├── blockchain/                  # Optional Hardhat smart contracts
├── data/                        # Public templates and reference assets
├── docker/                      # Entrypoint, setup and Nginx production
├── docs/                        # Documentation
├── templates/                   # HTML pages
├── tests/                       # Python unit tests
├── docker-compose.yml           # Docker local
├── docker-compose.prod.yml      # Docker production avec Nginx
├── obns.env.example          # Exemple de configuration shell
├── requirements.txt             # App dependencies
├── requirements-blockchain.txt  # Optional EVM dependencies
└── obns.sh                   # Script local de gestion serveur
```

Runtime directories and files (`data/issued/`, `data/baked/`, `data/registry.db`, `runtime-data/`, `.env`, `obns.env`, certificates, logs) must not be committed.

## Documentation

The full index is available in [`docs/README.md`](docs/README.md).

Main documents:

- [`docs/operator-guide.md`](docs/operator-guide.md) — operator guide.
- [`docs/guide-edition-modele-constructeur.md`](docs/guide-edition-modele-constructeur.md) — badge constructor guide.
- [`docs/guide-emission-groupee-csv.md`](docs/guide-emission-groupee-csv.md) — CSV/XLSX batch issuance guide.
- [`docs/verification-desk.md`](docs/verification-desk.md) — verification desk.
- [`docs/technical-baking-verification.md`](docs/technical-baking-verification.md) — PNG baking and Open Badges verification.
- [`docs/blockchain-anchoring.md`](docs/blockchain-anchoring.md) — local proofs and anchoring model.
- [`docs/blockchain-evm-anchoring.md`](docs/blockchain-evm-anchoring.md) — EVM anchoring.
- [`docs/revocation-model.md`](docs/revocation-model.md) — local revocation.
- [`docs/openbadges-validator-keys-reference.md`](docs/openbadges-validator-keys-reference.md) — Open Badges compatibility reference.

Working notes, plans, drafts and historical documents must stay out of Git, for example in `local-notes/`.

## Prerequisites

- Python 3 with `venv` and `pip`.
- Docker and Docker Compose for containerized deployment.
- Node.js/npm only for contracts in `blockchain/`.

## Local installation with virtualenv

From the project root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Then run the app from the project root:

```bash
cd OBadgeNS
cp obns.env.example obns.env
# edit obns.env before real issuance
./obns.sh start
./obns.sh status
./obns.sh logs
./obns.sh stop
```

The `obns.sh` script loads `obns.env` if present, uses the local virtualenv and starts Uvicorn.

Equivalent manual launch:

```bash
cd OBadgeNS
OBNS_BASE_URL=http://127.0.0.1:8000 \
.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Essential configuration

Main variables:

```text
OBNS_HOST=0.0.0.0
OBNS_PORT=8000
OBNS_BASE_URL=https://your-domain.example
OBNS_REGISTRY_DB=/path/to/registry.db
OBNS_ENV=development|production
OBNS_AUTH_USERNAME=admin83
OBNS_AUTH_PASSWORD=<strong secret>
OBNS_AUTH_SECRET=<strong secret>
OBNS_SEARCH_PEPPER=<stable secret>
OBNS_EMBED_ADMIN_RECIPIENT=false
OBNS_MAX_PNG_UPLOAD_BYTES=52428800
OBNS_MAX_CSV_UPLOAD_BYTES=10485760
OBNS_MAX_IMAGE_PIXELS=50000000
```

`OBNS_BASE_URL` is critical: this URL is embedded in assertions, HostedBadges and QR codes. It must be set before any real issuance.

In production (`OBNS_ENV=production` or `prod`), the app rejects weak development secrets.

## Docker

### Local demo

From the project root:

```bash
cp .env.docker.example .env
# edit .env if needed
docker compose up -d --build
```

App: `http://localhost:8000`.

Generated data is persisted in `runtime-data/`, mounted in the container at `/app/data`.

Useful commands:

```bash
docker compose ps
docker compose logs -f obns
docker compose down
```

### Production HTTPS with Nginx

From the project root:

```bash
cp .env.production.example .env
# edit .env: domain, OBNS_BASE_URL, strong secrets
# place certificates in docker/nginx/certs/fullchain.pem and privkey.pem
docker compose -f docker-compose.prod.yml up -d --build
```

Recommended architecture:

```text
Internet -> Nginx HTTPS -> OBadgeNS FastAPI -> runtime-data
```

The reverse proxy keeps verification endpoints public and protects operator routes via `auth_request`. Sensitive routes are also protected server-side by FastAPI.

Production assumptions and required safety settings are documented in [`docs/production-deployment.md`](docs/production-deployment.md).

## Security and privacy

- Never commit `.env`, `obns.env`, `runtime-data/`, `data/issued/`, `data/baked/`, `data/registry.db`, TLS certificates, logs or backups.
- Generate strong values for `OBNS_AUTH_PASSWORD`, `OBNS_AUTH_SECRET` and `OBNS_SEARCH_PEPPER`.
- Keep `.env`/`obns.env`, `runtime-data/` or `data/registry.db`, assertions and baked PNGs out of Git.
- By default, the full email is not embedded in the public assertion or baked PNG (`OBNS_EMBED_ADMIN_RECIPIENT=false`).
- The local SQLite registry may contain administrative personal data: it must be protected and backed up as sensitive data.
- No personal data is sent on-chain by the EVM provider; only an opaque hash is transmitted.

## Main endpoints

### Public

| Endpoint | Role |
| --- | --- |
| `GET /issuers/main` | Public OBadgeNS issuer profile. |
| `GET /badges/blockchain-foundations` | Public BadgeClass. |
| `GET /assertions/{id}` | Hosted Open Badges assertion. |
| `GET /assets/{asset}` | Public assets. |
| `GET /verify/{id}` or `GET /verify?badge_id=...` | JSON verification by ID. |
| `GET /verify/badge/{id}` | Human-readable verification page. |
| `GET /verify/qr/{id}` | Public mobile QR verification page. |
| `POST /verify-baked` | Uploaded baked PNG verification. |
| `POST /verify-online` | Controlled remote assertion verification. |

### Operator / admin

These routes require an admin session:

| Endpoint | Role |
| --- | --- |
| `GET /` | Admin console. |
| `POST /issue` | JSON issuance. |
| `POST /issue-baked` | Baked PNG issuance. |
| `GET /verify-desk` | Verification desk. |
| `GET /api/dashboard/stats` | Local statistics. |
| `GET /api/badges` / `GET /api/badges/search` | Browse and search. |
| `GET/PUT/DELETE /api/badges/{id}` | Badge administration. |
| `GET /api/badges/{id}/proof` | Local proof. |
| `POST /api/badges/{id}/revoke` | Local revocation. |
| `POST /api/badges/{id}/anchor` | Optional anchoring. |
| `GET /api/badges/{id}/audit` | Audit trail. |
| `GET/POST/PUT/DELETE /badge-constructor/...` | Constructor, templates and batch issuance. |

## Open Badges implementation

OBadgeNS produces **HostedBadge** type Open Badges 2.0 credentials:

- `Issuer` publicly resolved at `/issuers/main`.
- `BadgeClass` publicly resolved at `/badges/blockchain-foundations`.
- `Assertion` publicly resolved at `/assertions/{uuid}`.
- `recipient.identity` hashed as `sha256$...`.
- `verification.type=HostedBadge` with public assertion URL.
- Useful metadata: `@language`, `expires`, `evidence`, `tags`, `alignment` per template.

JSON assertions in `data/issued/` remain the canonical source. The SQLite registry is an administrative and technical index.

## Baked PNG, QR and verification

Baking injects the JSON assertion into a PNG `tEXt` chunk with keyword `openbadges`. The visible QR code points to:

```text
<OBNS_BASE_URL>/verify/qr/<assertion_id>
```

Baked PNG verification extracts the `openbadges` chunk. Public QR verification uses the local registry, revocation and local proof when available.

## Proofs, revocation and blockchain

Each issued badge can have a local proof:

```text
Open Badges Assertion -> canonical payload -> SHA-256 -> credential_proofs
```

Possible public states: `matches`, `mismatch`, `missing`, `unavailable`.

Blockchain anchoring is optional:

```text
OBNS_ANCHORING_PROVIDER=mock|evm
```

Pour EVM :

```bash
pip install -r requirements-blockchain.txt
```

Puis configurer localement, sans committer de secrets :

```text
OBNS_EVM_RPC_URL=
OBNS_EVM_CHAIN_ID=
OBNS_EVM_CONTRACT_ADDRESS=
OBNS_EVM_CONTRACT_VERSION=registry
OBNS_BLOCKCHAIN_VERIFY_BASE_URL=https://verify.obadgens.example
OBNS_EVM_PRIVATE_KEY=
OBNS_EVM_NETWORK_LABEL=hardhat-local
OBNS_EVM_EXPLORER_TX_URL_TEMPLATE=
OBNS_EVM_CONFIRMATION_TIMEOUT_SECONDS=120
```

Contrats :

```bash
cd blockchain
npm install
npm test
npm run deploy:registry:local
npm run deploy:registry:sepolia
```

## Tests

From the workspace root:

```bash
.venv/bin/python -m pytest obns/tests -q
```

From the project root with virtualenv activated:

```bash
pytest tests -q
```

Blockchain tests:

```bash
cd blockchain
npm test
```

## Attribution

OBadgeNS is a project developed for OBadgeNS.

Functional design, software development, technical documentation and integration: © 2026 Nikolay Semin. All rights reserved.

Reuse of code, documentation or design elements must retain this attribution notice unless prior written authorization is obtained.
