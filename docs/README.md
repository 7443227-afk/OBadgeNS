# OBadgeNS — Documentation maintenue

Ce dossier contient uniquement la documentation finale conservée dans Git pour le projet OBadgeNS. Les notes de travail, plans, rapports, brouillons, documents datés et supports internes sont archivés localement dans `local-notes/`, dossier ignoré par Git.

## Guides utilisateur et opérateur

| Document | Public | Contenu |
| --- | --- | --- |
| [`operator-guide.md`](operator-guide.md) | Operator, opérateur, secrétariat pédagogique | Parcours courant : émettre, vérifier, transmettre et contrôler un badge OBadgeNS. |
| [`guide-edition-modele-constructeur.md`](guide-edition-modele-constructeur.md) | Opérateur avancé, référent pédagogique | Création et modification des modèles de badges, champs dynamiques, QR et prévisualisation. |
| [`guide-emission-groupee-csv.md`](guide-emission-groupee-csv.md) | Opérateur, référent import | Préparer un CSV/XLSX, prévisualiser, émettre un lot, comprendre les rapports et statuts. |
| [`verification-desk.md`](verification-desk.md) | Opérateur, support, recruteur interne | Utilisation du bureau de vérification pour contrôler un PNG et lire les informations essentielles. |

## Documentation technique

| Document | Public | Contenu |
| --- | --- | --- |
| [`technical-baking-verification.md`](technical-baking-verification.md) | Développeur, intégrateur | Injection/extraction Open Badges dans PNG, vérification baked, compatibilité. |
| [`openbadges-validator-keys-reference.md`](openbadges-validator-keys-reference.md) | Développeur, référent conformité | Clés Open Badges importantes et points contrôlés par les validateurs. |
| [`revocation-model.md`](revocation-model.md) | Développeur, administrateur technique | Modèle de révocation locale et affichage public contrôlé. |
| [`blockchain-anchoring.md`](blockchain-anchoring.md) | Développeur, architecte | Preuve locale par hash, audit, providers d'ancrage et modèle fonctionnel. |
| [`blockchain-evm-anchoring.md`](blockchain-evm-anchoring.md) | Développeur blockchain | Configuration EVM, contrat `OBadgeNSRegistry`, scripts Hardhat et vérification externe. |
| [`production-deployment.md`](production-deployment.md) | DevOps, administrateur technique | Hypothèses de déploiement production, secrets requis, shutdown et contrôles opérationnels. |

## Règles de maintien

- Garder ici seulement les documents utiles au projet final.
- Ne pas ajouter de plans de travail, rapports datés, TODO, brouillons ou notes de travail dans `docs/`.
- Placer les documents non publiables ou historiques dans `local-notes/`.
- Vérifier que les liens depuis `README.md` pointent vers des fichiers existants.
- Mettre à jour cet index lorsqu'un document final est ajouté, renommé ou supprimé.
