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
│   ├── verifier.py              # Vérification JSON/PNG
│   ├── baker.py                 # Injection/extraction du chunk PNG openbadges
│   ├── database.py              # Registre SQLite et schéma local
│   ├── proofs/                  # Preuves, audit, révocation, ancrage
│   └── routes/badge_constructor # Constructeur et émission groupée
├── blockchain/                  # Smart contracts Hardhat optionnels
├── data/                        # Templates publics et assets de référence
├── docker/                      # Entrypoint, setup et Nginx production
├── docs/                        # Documentation finale maintenue
├── templates/                   # Pages HTML
├── tests/                       # Tests unitaires Python
├── docker-compose.yml           # Docker local
├── docker-compose.prod.yml      # Docker production avec Nginx
├── obns.env.example          # Exemple de configuration shell
├── requirements.txt             # Dépendances applicatives
├── requirements-blockchain.txt  # Dépendances EVM optionnelles
└── obns.sh                   # Script local de gestion serveur
```

Runtime directories and files (`data/issued/`, `data/baked/`, `data/registry.db`, `runtime-data/`, `.env`, `obns.env`, certificates, logs) must not be committed.

## Documentation maintenue

L'index complet est disponible dans [`docs/README.md`](docs/README.md).

Documents principaux :

- [`docs/operator-guide.md`](docs/operator-guide.md) — guide opérateur.
- [`docs/guide-edition-modele-constructeur.md`](docs/guide-edition-modele-constructeur.md) — constructeur de modèles.
- [`docs/guide-emission-groupee-csv.md`](docs/guide-emission-groupee-csv.md) — émission groupée CSV/XLSX.
- [`docs/verification-desk.md`](docs/verification-desk.md) — bureau de vérification.
- [`docs/technical-baking-verification.md`](docs/technical-baking-verification.md) — baking PNG et vérification Open Badges.
- [`docs/blockchain-anchoring.md`](docs/blockchain-anchoring.md) — preuves locales et modèle d'ancrage.
- [`docs/blockchain-evm-anchoring.md`](docs/blockchain-evm-anchoring.md) — ancrage EVM.
- [`docs/revocation-model.md`](docs/revocation-model.md) — révocation locale.
- [`docs/openbadges-validator-keys-reference.md`](docs/openbadges-validator-keys-reference.md) — référence de compatibilité Open Badges.

Les notes de travail, plans, rapports, brouillons et documents historiques non publiables doivent rester hors Git, par exemple dans `local-notes/`.

## Prérequis

- Python 3 avec `venv` et `pip`.
- Docker et Docker Compose pour l'exploitation conteneurisée.
- Node.js/npm uniquement pour les contrats dans `blockchain/`.

## Installation locale avec virtualenv

Depuis la racine du projet :

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Lancer ensuite l'application depuis la racine du projet :

```bash
cd OBadgeNS
cp obns.env.example obns.env
# éditer obns.env avant une émission réelle
./obns.sh start
./obns.sh status
./obns.sh logs
./obns.sh stop
```

Le script `obns.sh` charge `obns.env` si le fichier existe, utilise le virtualenv local du projet et démarre Uvicorn.

Lancement manuel équivalent :

```bash
cd OBadgeNS
OBNS_BASE_URL=http://127.0.0.1:8000 \
.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Configuration essentielle

Variables principales :

```text
OBNS_HOST=0.0.0.0
OBNS_PORT=8000
OBNS_BASE_URL=https://votre-domaine.example
OBNS_REGISTRY_DB=/chemin/vers/registry.db
OBNS_ENV=development|production
OBNS_AUTH_USERNAME=admin83
OBNS_AUTH_PASSWORD=<secret fort>
OBNS_AUTH_SECRET=<secret fort>
OBNS_SEARCH_PEPPER=<secret stable>
OBNS_EMBED_ADMIN_RECIPIENT=false
OBNS_MAX_PNG_UPLOAD_BYTES=52428800
OBNS_MAX_CSV_UPLOAD_BYTES=10485760
OBNS_MAX_IMAGE_PIXELS=50000000
```

`OBNS_BASE_URL` est critique : cette URL est inscrite dans les assertions, les HostedBadges et les QR codes. Elle doit être définie avant toute émission réelle.

En production (`OBNS_ENV=production` ou `prod`), l'application refuse les secrets faibles de développement.

## Docker

### Démonstration locale

Depuis la racine du projet :

```bash
cp .env.docker.example .env
# éditer .env si nécessaire
docker compose up -d --build
```

Application : `http://localhost:8000`.

Les données générées sont persistées dans `runtime-data/`, monté dans le conteneur en `/app/data`.

Commandes utiles :

```bash
docker compose ps
docker compose logs -f obns
docker compose down
```

### Production HTTPS avec Nginx

Depuis la racine du projet :

```bash
cp .env.production.example .env
# éditer .env : domaine, OBNS_BASE_URL, secrets forts
# placer les certificats dans docker/nginx/certs/fullchain.pem et privkey.pem
docker compose -f docker-compose.prod.yml up -d --build
```

Architecture recommandée :

```text
Internet -> Nginx HTTPS -> OBadgeNS FastAPI -> runtime-data
```

Le reverse proxy laisse publics les endpoints nécessaires à la vérification Open Badges et protège les routes opérateur via `auth_request`. Les routes sensibles restent également protégées côté FastAPI.

Production assumptions and required safety settings are documented in [`docs/production-deployment.md`](docs/production-deployment.md).

## Sécurité et confidentialité

- Ne jamais committer `.env`, `obns.env`, `runtime-data/`, `data/issued/`, `data/baked/`, `data/registry.db`, certificats TLS, logs ou sauvegardes.
- Générer des valeurs fortes pour `OBNS_AUTH_PASSWORD`, `OBNS_AUTH_SECRET` et `OBNS_SEARCH_PEPPER`.
- Sauvegarder hors Git `.env`/`obns.env`, `runtime-data/` ou `data/registry.db`, les assertions et les PNG baked.
- Par défaut, l'email complet n'est pas inscrit dans l'assertion publique ni dans le PNG baked (`OBNS_EMBED_ADMIN_RECIPIENT=false`).
- Le registre SQLite local peut contenir des données personnelles administratives : il doit être protégé et sauvegardé comme donnée sensible.
- Aucune donnée personnelle n'est envoyée on-chain par le provider EVM ; seul un hash opaque est transmis.

## Endpoints principaux

### Publics

| Endpoint | Rôle |
| --- | --- |
| `GET /issuers/main` | Profil public de l'émetteur OBadgeNS. |
| `GET /badges/blockchain-foundations` | BadgeClass public. |
| `GET /assertions/{id}` | Assertion Open Badges hébergée. |
| `GET /assets/{asset}` | Assets publics. |
| `GET /verify/{id}` ou `GET /verify?badge_id=...` | Vérification JSON par identifiant. |
| `GET /verify/badge/{id}` | Page humaine de vérification. |
| `GET /verify/qr/{id}` | Page mobile publique pour QR. |
| `POST /verify-baked` | Vérification d'un PNG baked uploadé. |
| `POST /verify-online` | Vérification distante contrôlée d'une assertion publique. |

### Opérateur / administrateur

Ces routes nécessitent une session administrateur :

| Endpoint | Rôle |
| --- | --- |
| `GET /` | Console d'administration. |
| `POST /issue` | Émission JSON. |
| `POST /issue-baked` | Émission PNG baked. |
| `GET /verify-desk` | Bureau de vérification. |
| `GET /api/dashboard/stats` | Statistiques locales. |
| `GET /api/badges` / `GET /api/badges/search` | Consultation et recherche. |
| `GET/PUT/DELETE /api/badges/{id}` | Administration d'un badge. |
| `GET /api/badges/{id}/proof` | Preuve locale. |
| `POST /api/badges/{id}/revoke` | Révocation locale. |
| `POST /api/badges/{id}/anchor` | Ancrage optionnel. |
| `GET /api/badges/{id}/audit` | Journal d'audit. |
| `GET/POST/PUT/DELETE /badge-constructor/...` | Constructeur, modèles et émission groupée. |

## Open Badges implémenté

OBadgeNS produit des badges de type **HostedBadge** Open Badges 2.0 :

- `Issuer` public résolu via `/issuers/main`.
- `BadgeClass` public résolu via `/badges/blockchain-foundations`.
- `Assertion` publique résolue via `/assertions/{uuid}`.
- `recipient.identity` hashé au format `sha256$...`.
- `verification.type=HostedBadge` avec URL publique de l'assertion.
- Métadonnées utiles : `@language`, `expires`, `evidence`, `tags`, `alignment` selon les templates.

Les assertions JSON dans `data/issued/` restent la source canonique. Le registre SQLite est un index administratif et technique.

## PNG baked, QR et vérification

Le baking injecte l'assertion JSON dans un chunk PNG `tEXt` dont le mot-clé est `openbadges`. Le QR visible est ajouté séparément à l'image et pointe vers :

```text
<OBNS_BASE_URL>/verify/qr/<assertion_id>
```

La vérification d'un PNG baked extrait le chunk `openbadges`. La vérification publique par QR s'appuie sur le registre local, la révocation et la preuve locale si disponibles.

## Preuves, révocation et blockchain

Chaque badge émis peut disposer d'une preuve locale :

```text
Assertion Open Badges -> payload canonique -> SHA-256 -> credential_proofs
```

États publics possibles : `matches`, `mismatch`, `missing`, `unavailable`.

L'ancrage blockchain est optionnel :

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

Depuis la racine de l'espace de travail :

```bash
.venv/bin/python -m pytest obns/tests -q
```

Depuis la racine du projet avec le virtualenv activé :

```bash
pytest tests -q
```

Tests blockchain :

```bash
cd blockchain
npm test
```

## Attribution

OBadgeNS est un projet développé pour OBadgeNS.

Conception fonctionnelle, développement logiciel, documentation technique et intégration : © 2026 Nikolay Semin. Tous droits réservés.

La réutilisation du code, de la documentation ou des éléments de conception doit conserver cette mention d'attribution, sauf autorisation écrite préalable.
