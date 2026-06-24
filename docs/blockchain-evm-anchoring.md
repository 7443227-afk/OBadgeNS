# OBadgeNS — Ancrage blockchain EVM avec OBadgeNSRegistry

Date : 17/06/2026  
Projet : OBadgeNS  
Objet : procédure d'intégration Hardhat/Sepolia pour le provider EVM optionnel basé sur `OBadgeNSRegistry`

---

## 1. Objectif

Cette page décrit le flux permettant de valider l'ancrage EVM réel de OBadgeNS avec le contrat `OBadgeNSRegistry`, en local Hardhat ou sur Sepolia.

L'objectif est limité : vérifier que le provider `evm` peut publier uniquement le digest `bytes32` du badge, récupérer un `tx_hash`, enregistrer le `block_number` dans SQLite et relire le statut public via `getStatus(bytes32)` / `isValid(bytes32)`.

OBadgeNS doit continuer à fonctionner sans blockchain. Cette procédure est donc optionnelle et ne doit pas modifier le runtime principal.

---

## 2. Règles de sécurité et de confidentialité

Le contrat `OBadgeNSRegistry` ne reçoit qu'une seule donnée métier :

```text
bytes32 credentialHash
```

Cette valeur provient du hash local :

```text
sha256:<64 hex>
```

Le provider EVM convertit les 64 caractères hexadécimaux en `bytes32` avant l'appel au contrat.

Le registre conserve uniquement un statut technique :

```text
anchored / revoked / anchoredAt / revokedAt / anchoredBy / revokedBy
```

Ne jamais envoyer on-chain :

- nom ;
- email ;
- assertion JSON ;
- PNG ;
- payload canonique ;
- `admin_recipient` ;
- `search` ;
- raison détaillée de révocation ;
- `assertion_id` dans cette version ;
- secret, seed phrase ou clé privée réelle.

Les clés privées affichées par Hardhat sont publiques et uniquement destinées au développement local. Elles ne doivent jamais être utilisées sur un réseau réel.

---

## 3. Prérequis

Depuis la racine de l'espace de travail :

```bash
cd /home/ubuntu/projects/OBadgeNS
```

Installer les dépendances Python principales si nécessaire :

```bash
.venv/bin/pip install -r requirements.txt
```

Installer les dépendances blockchain Python uniquement pour cette intégration locale :

```bash
.venv/bin/pip install -r requirements-blockchain.txt
```

Installer les dépendances Node du sous-projet Hardhat si `node_modules/` n'existe pas :

```bash
cd blockchain
npm install
```

`requirements.txt` reste inchangé : `web3` n'est pas une dépendance obligatoire de OBadgeNS.

---

## 4. Lancer le nœud Hardhat local

Dans un terminal dédié :

```bash
cd /home/ubuntu/projects/OBadgeNS/blockchain
npx hardhat node --hostname 127.0.0.1
```

Le RPC local attendu est :

```text
http://127.0.0.1:8545
```

La chaîne Hardhat locale utilise généralement :

```text
chainId = 31337
```

---

## 5. Déployer le contrat localement

Dans un autre terminal :

```bash
cd /home/ubuntu/projects/OBadgeNS/blockchain
npm run deploy:registry:local
```

Sortie attendue :

```text
OBadgeNSRegistry déployé : 0x...
network: localhost
chainId: 31337
```

Conserver cette adresse uniquement dans l'environnement local, par exemple :

```bash
export OBNS_EVM_CONTRACT_ADDRESS=0x...
export OBNS_EVM_CONTRACT_VERSION=registry
```

---

## 6. Configurer OBadgeNS pour l'intégration locale

Exemple de configuration locale Hardhat :

```bash
export OBNS_EVM_RPC_URL=http://127.0.0.1:8545
export OBNS_EVM_CHAIN_ID=31337
export OBNS_EVM_CONTRACT_ADDRESS=0x...
export OBNS_EVM_CONTRACT_VERSION=registry
export OBNS_BLOCKCHAIN_VERIFY_BASE_URL=https://verify.obadgens.example
export OBNS_EVM_PRIVATE_KEY=0x...
export OBNS_EVM_NETWORK_LABEL=hardhat-local
export OBNS_EVM_EXPLORER_TX_URL_TEMPLATE=
export OBNS_EVM_CONFIRMATION_TIMEOUT_SECONDS=120
```

Règles de durcissement appliquées par OBadgeNS :

- `OBNS_EVM_CONTRACT_ADDRESS` doit être au format `0x` + 40 caractères hexadécimaux ;
- `OBNS_EVM_CONTRACT_VERSION=registry` utilise le nouveau contrat `OBadgeNSRegistry` ; `v2` reste disponible pour l'ancien `OBadgeNSAnchorV2` ;
- `OBNS_BLOCKCHAIN_VERIFY_BASE_URL` prépare l'URL du vérificateur blockchain statique indépendant ;
- une adresse invalide bloque l'ancrage EVM et la vérification read-only avant tout import de `web3` ;
- `OBNS_EVM_CONFIRMATION_TIMEOUT_SECONDS` doit être strictement positif ; une valeur vide, invalide, nulle ou négative retombe sur la valeur par défaut `120` ;
- ces contrôles restent locaux et ne rendent pas la blockchain obligatoire.

Pour que l'API utilise EVM par défaut si le corps ne précise pas de provider :

```bash
export OBNS_ANCHORING_PROVIDER=evm
```

Sinon, garder le comportement par défaut :

```bash
export OBNS_ANCHORING_PROVIDER=mock
```

et appeler explicitement le provider EVM dans le corps API.

Dans l'interface d'émission individuelle, un interrupteur permet aussi de demander l'ancrage EVM juste après l'émission. Cette option est désactivée par défaut et reste non bloquante : le badge est émis même si la transaction EVM échoue.

Ne pas écrire de clé privée réelle dans un fichier versionné. Utiliser un `.env` local non commité ou des variables d'environnement de session.

---

## 7. Tester via l'API OBadgeNS

Démarrer OBadgeNS avec l'environnement configuré, puis émettre un badge normalement. Une preuve locale est créée automatiquement à l'émission.

Demander ensuite un ancrage EVM explicite :

```bash
curl -X POST "http://127.0.0.1:8000/api/badges/<assertion_id>/anchor" \
  -H "Content-Type: application/json" \
  --cookie "obns_auth=<cookie_admin>" \
  -d '{"provider":"evm","actor":"admin","process":true}'
```

Réponse attendue :

```json
{
  "assertion_id": "...",
  "transaction": {
    "status": "anchored",
    "provider": "evm",
    "network": "hardhat-local",
    "tx_hash": "0x...",
    "block_number": 2,
    "error_message": null
  }
}
```

Vérifier l'historique d'ancrage :

```bash
curl "http://127.0.0.1:8000/api/badges/<assertion_id>/anchoring" \
  --cookie "obns_auth=<cookie_admin>"
```

---

## 7 bis. Préparer un déploiement Sepolia testnet

Sepolia permet de tester OBadgeNS sur un réseau EVM public sans passer directement en production. Le provider Python reste le même (`provider="evm"`) : seule la configuration change.

### Variables pour déployer le contrat

Le sous-projet Hardhat lit les variables suivantes depuis l'environnement local :

```bash
export SEPOLIA_RPC_URL=https://sepolia.infura.io/v3/votre-projet
export SEPOLIA_DEPLOYER_PRIVATE_KEY=0xcle-privee-deployeur-testnet
```

La clé `SEPOLIA_DEPLOYER_PRIVATE_KEY` sert uniquement au déploiement du contrat. Elle peut être différente de la clé utilisée ensuite par OBadgeNS pour les transactions d'ancrage.

Déployer sur Sepolia :

```bash
cd /home/ubuntu/projects/OBadgeNS/blockchain
npm run deploy:registry:sepolia
```

Sortie attendue :

```text
OBadgeNSRegistry déployé : 0x...
network: sepolia
chainId: 11155111
```

Conserver l'adresse affichée : elle devient `OBNS_EVM_CONTRACT_ADDRESS` côté runtime OBadgeNS.

### Variables runtime OBadgeNS pour Sepolia

Dans `obns.env` local non versionné, configurer par exemple :

```env
OBNS_EVM_RPC_URL=https://sepolia.infura.io/v3/votre-projet
OBNS_EVM_CHAIN_ID=11155111
OBNS_EVM_CONTRACT_ADDRESS=0xadresse-du-contrat-deploye-sur-sepolia
OBNS_EVM_CONTRACT_VERSION=registry
OBNS_BLOCKCHAIN_VERIFY_BASE_URL=https://verify.obadgens.example
OBNS_EVM_PRIVATE_KEY=0xcle-privee-wallet-ancrage-testnet
OBNS_EVM_NETWORK_LABEL=sepolia
OBNS_EVM_EXPLORER_TX_URL_TEMPLATE=https://sepolia.etherscan.io/tx/{tx_hash}
OBNS_EVM_CONFIRMATION_TIMEOUT_SECONDS=180
```

Puis redémarrer OBadgeNS normalement :

```bash
cd /home/ubuntu/projects/OBadgeNS
./obns.sh restart
```

### Règles Sepolia

- utiliser un wallet dédié testnet, jamais un wallet personnel ou de production ;
- prévoir du Sepolia ETH pour le gas ;
- ne jamais committer `SEPOLIA_RPC_URL`, `SEPOLIA_DEPLOYER_PRIVATE_KEY` ou `OBNS_EVM_PRIVATE_KEY` ;
- garder `OBNS_ANCHORING_PROVIDER=mock` par défaut tant que l'ancrage EVM doit rester explicite dans l'UI ;
- vérifier les transactions via `https://sepolia.etherscan.io/tx/<tx_hash>` ;
- ne publier on-chain que `bytes32 credentialHash`, sans nom, email, assertion JSON, PNG ni `assertion_id` ;
- le portefeuille d'exécution doit être propriétaire du contrat ou être autorisé par `setOperator(address,true)`.

Pour un lancement Docker futur, le même bloc `OBNS_EVM_*` devra être fourni au conteneur via `env_file` ou `environment`. Contrairement à Hardhat local, Sepolia ne nécessite pas de nœud local : OBadgeNS doit seulement pouvoir joindre le RPC configuré.

### Déploiement Sepolia réalisé le 16/06/2026

Un premier déploiement public Sepolia a été validé pour OBadgeNS :

```text
network = sepolia
chain_id = 11155111
contract = 0x0ECac02EB4B38A130492ED1Cb3b78C154B75B64e
```

Le code du contrat a été vérifié par RPC avec `eth_getCode` : le résultat n'était pas `0x`.

Un smoke-test du provider Python `EvmAnchoringProvider` a ensuite ancré un hash de test généré localement, sans donnée personnelle ni `assertion_id` on-chain :

```text
status = anchored
network = sepolia
tx_hash = 0x689375840199a811fbef64771bc5c1bb060053982e575ab1b009a4878895f5ef
block_number = 11072832
verification_status = verified
verified = True
```

Lien explorer public du smoke-test :

```text
https://sepolia.etherscan.io/tx/0x689375840199a811fbef64771bc5c1bb060053982e575ab1b009a4878895f5ef
```

Les secrets utilisés pour ce déploiement restent uniquement dans `obns.env` local non versionné. Les fichiers `obns.env` et `obns.env.backup*` doivent rester ignorés par Git.

### Smoke-test Sepolia sans afficher les secrets

Un script local réutilisable permet de contrôler la configuration EVM, le RPC, le code contrat et, sur demande explicite, d'envoyer une transaction de test hash-only :

```bash
cd /home/ubuntu/projects/OBadgeNS
../.venv/bin/python scripts/smoke_evm_anchor.py
```

Cette commande charge `obns.env` si le fichier existe et affiche seulement des indicateurs sûrs : présence du RPC, identifiant de chaîne, validité de l'adresse contrat, présence de la clé privée, réseau, résultat `eth_chainId` et présence de bytecode contrat. Elle n'affiche pas le RPC complet et n'affiche jamais la clé privée.

Pour envoyer une transaction Sepolia de test avec un hash aléatoire, utiliser l'option explicite :

```bash
cd /home/ubuntu/projects/OBadgeNS
../.venv/bin/python scripts/smoke_evm_anchor.py --anchor-random-hash
```

Sortie attendue :

```text
anchor.status= anchored
anchor.network= sepolia
anchor.tx_hash= 0x...
anchor.block_number= ...
verification.status= verified
verification.verified= True
```

Pour une vérification read-only sans transaction :

```bash
../.venv/bin/python scripts/smoke_evm_anchor.py --verify-hash sha256:<64-hex>
```

Attention : `--anchor-random-hash` consomme du Sepolia ETH et publie définitivement un hash opaque sur le contrat. Ne jamais utiliser de hash dérivé d'une donnée personnelle brute.

---

## 8. Test d'intégration Python local sans lancer l'UI

Pour valider le provider et la persistance SQLite sans passer par le navigateur, utiliser un script ponctuel non versionné ou une commande Python locale qui :

1. crée une assertion de test ;
2. calcule le hash via `HashService` ;
3. sauvegarde une `VerificationProof` dans une base SQLite temporaire ;
4. appelle `AnchoringService.demander_ancrage(..., provider="evm")` ;
5. traite la transaction ;
6. vérifie `status=anchored`, `tx_hash=0x...` et `block_number` non nul.

Exemple de résultat obtenu en intégration locale Hardhat :

```text
status = anchored
provider = evm
network = hardhat-local
tx_hash = 0x...
block_number = 2
```

---

## 9. Vérification blockchain publique du hash

Après un ancrage EVM confirmé, les pages publiques de vérification OBadgeNS affichent une vérification blockchain en lecture seule.

Les ancrages `mock` et `evm` sont affichés séparément. Ils ne sont pas mutuellement exclusifs : le `mock` sert au workflow local, tandis que `evm` représente la publication réelle du hash sur le contrat. La vérification blockchain publique utilise le dernier ancrage `evm` confirmé, même si une transaction `mock` plus récente existe.

Cette vérification :

- utilise le dernier ancrage local dont `provider=evm` et `status=anchored` ;
- relit uniquement le `credential_hash` local ;
- convertit `sha256:<64 hex>` en `bytes32` ;
- appelle `getStatus(bytes32)` et, pour `OBadgeNSRegistry`, `isValid(bytes32)` ;
- n'utilise pas `OBNS_EVM_PRIVATE_KEY` ;
- ne publie aucune donnée personnelle et ne crée aucune transaction.

La configuration minimale de lecture est :

```text
OBNS_EVM_RPC_URL
OBNS_EVM_CONTRACT_ADDRESS
OBNS_EVM_NETWORK_LABEL
```

Une URL d'explorer peut aussi être affichée à partir du `tx_hash` déjà public, sans appel RPC supplémentaire :

```bash
export OBNS_EVM_EXPLORER_TX_URL_TEMPLATE=https://sepolia.etherscan.io/tx/{tx_hash}
```

Cette option est purement informative :

- elle ne déclenche aucune transaction ;
- elle n'utilise pas `web3` ;
- elle n'utilise pas `OBNS_EVM_PRIVATE_KEY` ;
- elle n'ajoute aucune donnée on-chain ;
- elle n'est affichée que pour un ancrage `provider=evm` avec un `tx_hash` commençant par `0x`.

Si le template ne contient pas `{tx_hash}`, OBadgeNS ajoute le hash à la fin de l'URL. Exemple : `https://explorer.example/tx` devient `https://explorer.example/tx/0x...`.

Si `web3` ou la configuration RPC est absente, OBadgeNS continue de fonctionner. La page affiche alors un statut informatif, par exemple `Vérification blockchain non configurée` ou `Dépendance blockchain absente`.

En complément, OBadgeNS prépare une URL de secours vers un vérificateur blockchain indépendant :

```text
https://verify.obadgens.example/#/evm/<chainId>/<contractAddress>/<credentialHashBytes32>
```

Cette URL est affichée sur :

```text
GET /verify/badge/<assertion_id>
GET /verify/qr/<assertion_id>
```

Elle permet à terme de vérifier le hash directement depuis un site statique, même si le backend OBadgeNS principal est indisponible.

Les pages concernées sont :

```text
GET /verify/badge/<assertion_id>
GET /verify/qr/<assertion_id>
```

Important : la page publique contient toujours l'`assertion_id` car c'est son identifiant de consultation OBadgeNS, mais cet identifiant n'est pas envoyé au smart contract. Le contrat ne voit que le hash `bytes32`.

---

## 10. Vérifications de non-régression

Les tests unitaires Python doivent rester passants sans RPC réel obligatoire :

```bash
cd /home/ubuntu/projects/OBadgeNS
../.venv/bin/python -m pytest tests/unit -q
```

Les tests Hardhat doivent rester passants :

```bash
cd /home/ubuntu/projects/OBadgeNS/blockchain
npm test
```

Résultat de référence après intégration `OBadgeNSRegistry` du 17/06/2026 :

```text
Python tests ciblés : 46 passed, 15 warnings
Hardhat tests : 37 passing
```

---

## 11. Dépannage

### `Configuration EVM incomplète.`

Vérifier :

```text
OBNS_EVM_RPC_URL
OBNS_EVM_CONTRACT_ADDRESS
OBNS_EVM_PRIVATE_KEY
```

### `Dépendance optionnelle web3 non installée.`

Installer les dépendances optionnelles :

```bash
.venv/bin/pip install -r requirements-blockchain.txt
```

### `RPC EVM indisponible.`

Vérifier que le nœud Hardhat est lancé sur `127.0.0.1:8545`.

### Double ancrage refusé par le contrat

Le contrat refuse deux appels `anchor(bytes32)` avec le même hash. Pour refaire un test, utiliser une assertion différente ou redéployer le contrat sur un nœud Hardhat réinitialisé.

### `NOT_AUTHORIZED` lors de l'ancrage ou de la révocation

Avec `OBadgeNSRegistry`, seuls le propriétaire du contrat et les opérateurs autorisés peuvent appeler `anchor` et `revoke`. Vérifier que l'adresse correspondant à `OBNS_EVM_PRIVATE_KEY` est propriétaire ou a été autorisée avec `setOperator(address,true)`.

### Vérification blockchain publique non disponible

La vérification publique est read-only. Elle peut être indisponible même si OBadgeNS fonctionne correctement. Vérifier :

```text
OBNS_EVM_RPC_URL
OBNS_EVM_CONTRACT_ADDRESS
requirements-blockchain.txt installé si l'on veut activer web3
```

La clé privée n'est pas nécessaire pour cette vérification.

---

## 12. Limites actuelles

- Sepolia reste optionnel et dépend de la disponibilité du RPC, du solde gas du wallet runtime et de la configuration locale ;
- vérification blockchain publique limitée au dernier ancrage EVM local enregistré ;
- pas encore d'indexation externe des événements `CredentialAnchored` / `CredentialRevoked` ;
- lien explorer optionnel limité au `tx_hash`, sans indexation ni synchronisation externe.
