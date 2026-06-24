from __future__ import annotations

from dataclasses import dataclass
import importlib
import re
from typing import Protocol

from app.config import (
    get_evm_chain_id,
    get_evm_confirmation_timeout_seconds,
    get_evm_contract_address,
    get_evm_contract_version,
    get_evm_network_label,
    get_evm_private_key,
    get_evm_rpc_url,
    is_valid_evm_address,
)


SHA256_CREDENTIAL_HASH_RE = re.compile(r"^sha256:([0-9a-fA-F]{64})$")

OBNS_ANCHOR_V2_ABI = [
    {
        "inputs": [{"internalType": "bytes32", "name": "credentialHash", "type": "bytes32"}],
        "name": "anchor",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [{"internalType": "bytes32", "name": "credentialHash", "type": "bytes32"}],
        "name": "revoke",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [{"internalType": "bytes32", "name": "", "type": "bytes32"}],
        "name": "anchored",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"internalType": "bytes32", "name": "", "type": "bytes32"}],
        "name": "revoked",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"internalType": "bytes32", "name": "credentialHash", "type": "bytes32"}],
        "name": "getStatus",
        "outputs": [
            {"internalType": "bool", "name": "isHashAnchored", "type": "bool"},
            {"internalType": "bool", "name": "isHashRevoked", "type": "bool"},
        ],
        "stateMutability": "view",
        "type": "function",
    },
]

OBNS_REGISTRY_ABI = [
    {
        "inputs": [{"internalType": "bytes32", "name": "credentialHash", "type": "bytes32"}],
        "name": "anchor",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [{"internalType": "bytes32", "name": "credentialHash", "type": "bytes32"}],
        "name": "revoke",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [{"internalType": "bytes32", "name": "credentialHash", "type": "bytes32"}],
        "name": "getStatus",
        "outputs": [
            {"internalType": "bool", "name": "anchored", "type": "bool"},
            {"internalType": "bool", "name": "revoked", "type": "bool"},
            {"internalType": "uint64", "name": "anchoredAt", "type": "uint64"},
            {"internalType": "uint64", "name": "revokedAt", "type": "uint64"},
            {"internalType": "address", "name": "anchoredBy", "type": "address"},
            {"internalType": "address", "name": "revokedBy", "type": "address"},
        ],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"internalType": "bytes32", "name": "credentialHash", "type": "bytes32"}],
        "name": "isValid",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function",
    },
]

OBNS_ANCHOR_ABI = OBNS_REGISTRY_ABI


@dataclass(frozen=True)
class AnchoringProviderResult:
    """Résultat normalisé retourné par un provider d'ancrage."""

    status: str
    tx_hash: str | None = None
    block_number: int | None = None
    error_message: str | None = None
    network: str | None = None


class AnchoringProvider(Protocol):
    name: str
    network: str | None

    def anchor(self, transaction: dict) -> AnchoringProviderResult:
        """Ancre une transaction ou retourne un résultat contrôlé."""


class NoopAnchoringProvider:
    """Provider désactivé : aucune écriture externe n'est effectuée."""

    name = "noop"
    network = None

    def anchor(self, transaction: dict) -> AnchoringProviderResult:
        return AnchoringProviderResult(
            status="failed",
            error_message="Aucun provider d'ancrage réel n'est configuré.",
            network=self.network,
        )

    def revoke(self, transaction: dict) -> AnchoringProviderResult:
        return AnchoringProviderResult(
            status="not_configured",
            error_message="Aucun provider de révocation blockchain réel n'est configuré.",
            network=self.network,
        )


class MockAnchoringProvider:
    """Provider de démonstration : simule un ancrage réussi sans réseau."""

    name = "mock"
    network = "local-demo"

    def anchor(self, transaction: dict) -> AnchoringProviderResult:
        credential_hash = str(transaction.get("credential_hash") or "")
        suffix = credential_hash.replace("sha256:", "").replace("sha256$", "")[:16] or str(transaction.get("id"))
        return AnchoringProviderResult(
            status="anchored",
            tx_hash=f"mock:{suffix}",
            block_number=int(transaction.get("id") or 1),
            network=self.network,
        )

    def revoke(self, transaction: dict) -> AnchoringProviderResult:
        credential_hash = str(transaction.get("credential_hash") or "")
        suffix = credential_hash.replace("sha256:", "").replace("sha256$", "")[:16] or str(transaction.get("id"))
        return AnchoringProviderResult(
            status="revoked",
            tx_hash=f"mock-revoke:{suffix}",
            block_number=int(transaction.get("id") or 1),
            network=self.network,
        )


class EvmAnchoringProvider:
    """Provider EVM optionnel : ancre uniquement le digest SHA-256 opaque."""

    name = "evm"

    def __init__(self) -> None:
        self.network = get_evm_network_label()

    def anchor(self, transaction: dict) -> AnchoringProviderResult:
        return self._send_transaction(transaction, function_name="anchor", success_status="anchored", error_prefix="Erreur ancrage EVM")

    def revoke(self, transaction: dict) -> AnchoringProviderResult:
        return self._send_transaction(transaction, function_name="revoke", success_status="revoked", error_prefix="Erreur révocation EVM")

    def verifier_hash_ancre(self, credential_hash: str) -> dict[str, object]:
        """Vérifie en lecture seule si le digest est marqué comme ancré on-chain."""

        status = self.get_hash_status(credential_hash)
        if status.get("available") is not True:
            return {**status, "verified": False}
        anchored = bool(status.get("anchored"))
        return {**status, "verified": anchored, "status": "verified" if anchored else "not_found_on_chain"}

    def verifier_hash_revoque(self, credential_hash: str) -> dict[str, object]:
        """Vérifie en lecture seule si le digest est marqué comme révoqué on-chain."""

        status = self.get_hash_status(credential_hash)
        if status.get("available") is not True:
            return {
                **status,
                "verified": False,
                "revoked": False,
            }
        revoked = bool(status.get("revoked"))
        return {
            **status,
            "verified": revoked,
            "status": "revoked" if revoked else "not_revoked_on_chain",
        }

    def get_hash_status(self, credential_hash: str) -> dict[str, object]:
        """Lit getStatus(bytes32) si disponible, sans transaction ni clé privée."""

        read_context = self._prepare_read_context(credential_hash, private_key_required=False)
        if "error" in read_context:
            return read_context["error"]

        try:
            digest_bytes = read_context["digest_bytes"]
            status_values, is_registry_contract = self._read_contract_status(read_context)
            anchored, revoked, anchored_at, revoked_at, anchored_by, revoked_by = self._normalize_contract_status(status_values)
            valid = (
                bool(read_context["contract"].functions.isValid(digest_bytes).call())
                if is_registry_contract
                else bool(anchored and not revoked)
            )
            return self._status_result(
                available=True,
                anchored=bool(anchored),
                revoked=bool(revoked),
                valid=valid,
                anchored_at=anchored_at,
                revoked_at=revoked_at,
                anchored_by=anchored_by,
                revoked_by=revoked_by,
                status="revoked" if revoked else "valid" if valid else "not_found_on_chain",
            )
        except Exception as exc:
            return self._status_result(
                available=False,
                anchored=False,
                revoked=False,
                valid=False,
                status="status_failed",
                error_message=f"Erreur statut EVM : {exc}",
            )

    def _send_transaction(
        self,
        transaction: dict,
        *,
        function_name: str,
        success_status: str,
        error_prefix: str,
    ) -> AnchoringProviderResult:
        read_context = self._prepare_read_context(str(transaction.get("credential_hash") or ""), private_key_required=True)
        if "error_message" in read_context:
            error_status = str(read_context.get("status") or "failed") if function_name == "revoke" else "failed"
            return self._failed(str(read_context["error_message"]), status=error_status)

        try:
            w3 = read_context["w3"]
            contract = read_context["contract"]
            digest_bytes = read_context["digest_bytes"]
            private_key = read_context["private_key"]
            account = w3.eth.account.from_key(private_key)
            tx_params = {
                "from": account.address,
                "nonce": w3.eth.get_transaction_count(account.address),
            }
            chain_id = get_evm_chain_id()
            if chain_id is not None:
                tx_params["chainId"] = chain_id

            contract_function = getattr(contract.functions, function_name)(digest_bytes)
            built_tx = contract_function.build_transaction(tx_params)
            signed_tx = w3.eth.account.sign_transaction(built_tx, private_key=private_key)
            raw_tx = getattr(signed_tx, "rawTransaction", None) or getattr(signed_tx, "raw_transaction")
            tx_hash = w3.eth.send_raw_transaction(raw_tx)
            receipt = w3.eth.wait_for_transaction_receipt(
                tx_hash,
                timeout=get_evm_confirmation_timeout_seconds(),
            )
            block_number = self._receipt_get(receipt, "blockNumber")
            return AnchoringProviderResult(
                status=success_status,
                tx_hash=self._to_hex(w3, tx_hash),
                block_number=int(block_number) if block_number is not None else None,
                network=self.network,
            )
        except Exception as exc:
            return self._failed(f"{error_prefix} : {exc}")

    def _prepare_read_context(self, credential_hash: str, *, private_key_required: bool) -> dict[str, object]:
        digest_match = SHA256_CREDENTIAL_HASH_RE.match(str(credential_hash or ""))
        if not digest_match:
            return self._context_error(
                "invalid_hash",
                "Hash credential invalide : format sha256:<64 hex> attendu.",
                private_key_required=private_key_required,
            )

        rpc_url = get_evm_rpc_url()
        contract_address = get_evm_contract_address()
        private_key = get_evm_private_key() if private_key_required else None
        if not rpc_url or not contract_address or (private_key_required and not private_key):
            return self._context_error(
                "not_configured" if private_key_required else "configuration_incomplete",
                "Configuration EVM incomplète.",
                private_key_required=private_key_required,
            )
        if not is_valid_evm_address(contract_address):
            return self._context_error(
                "invalid_contract_address",
                "Adresse de contrat EVM invalide.",
                private_key_required=private_key_required,
            )

        try:
            web3_module = importlib.import_module("web3")
        except ImportError:
            return self._context_error(
                "dependency_missing",
                "Dépendance optionnelle web3 non installée.",
                private_key_required=private_key_required,
            )

        try:
            web3_class = web3_module.Web3
            w3 = web3_class(web3_class.HTTPProvider(rpc_url))
            if hasattr(w3, "is_connected") and not w3.is_connected():
                return self._context_error(
                    "rpc_unavailable",
                    "RPC EVM indisponible.",
                    private_key_required=private_key_required,
                )

            checksum_address = web3_class.to_checksum_address(contract_address)
            contract = w3.eth.contract(address=checksum_address, abi=self._contract_abi())
            return {
                "w3": w3,
                "contract": contract,
                "contract_address": checksum_address,
                "digest_bytes": bytes.fromhex(digest_match.group(1)),
                "private_key": private_key,
            }
        except Exception as exc:
            return self._context_error(
                "configuration_failed",
                f"Erreur configuration EVM : {exc}",
                private_key_required=private_key_required,
            )

    def _context_error(self, status: str, message: str, *, private_key_required: bool) -> dict[str, object]:
        if private_key_required:
            return {"status": status, "error_message": message}
        return {
            "error": self._status_result(
                available=False,
                anchored=False,
                revoked=False,
                valid=False,
                status=status,
                error_message=message,
            )
        }

    def _failed(self, message: str, *, status: str = "failed") -> AnchoringProviderResult:
        return AnchoringProviderResult(status=status, error_message=message, network=self.network)

    def _status_result(
        self,
        *,
        available: bool,
        anchored: bool,
        revoked: bool,
        valid: bool | None = None,
        anchored_at: int | None = None,
        revoked_at: int | None = None,
        anchored_by: str | None = None,
        revoked_by: str | None = None,
        status: str,
        error_message: str | None = None,
    ) -> dict[str, object]:
        return {
            "available": available,
            "anchored": anchored,
            "revoked": revoked,
            "valid": bool(anchored and not revoked) if valid is None else valid,
            "anchored_at": anchored_at,
            "revoked_at": revoked_at,
            "anchored_by": anchored_by,
            "revoked_by": revoked_by,
            "status": status,
            "provider": self.name,
            "network": self.network,
            "error_message": error_message,
        }

    @staticmethod
    def _normalize_contract_status(status_values: object) -> tuple[bool, bool, int | None, int | None, str | None, str | None]:
        values = list(status_values) if isinstance(status_values, (list, tuple)) else []
        if len(values) >= 6:
            return bool(values[0]), bool(values[1]), int(values[2]), int(values[3]), str(values[4]), str(values[5])
        if len(values) >= 2:
            return bool(values[0]), bool(values[1]), None, None, None, None
        return False, False, None, None, None, None

    def _read_contract_status(self, read_context: dict[str, object]) -> tuple[object, bool]:
        """Lit getStatus avec compatibilité automatique Registry/V2.

        Les déploiements historiques OBadgeNSAnchorV2 retournent seulement
        (bool anchored, bool revoked). Si la configuration pointe encore vers
        un tel contrat alors que la version par défaut attend OBadgeNSRegistry
        (6 valeurs), web3 échoue au décodage. Dans ce cas précis, on relit le
        même contrat avec l'ABI V2 au lieu d'afficher une erreur publique.
        """

        contract = read_context["contract"]
        digest_bytes = read_context["digest_bytes"]
        try:
            return contract.functions.getStatus(digest_bytes).call(), self._is_registry_contract()
        except Exception as exc:
            if not self._is_registry_contract() or not self._is_contract_decode_error(exc):
                raise

            fallback_contract = read_context["w3"].eth.contract(  # type: ignore[attr-defined]
                address=read_context["contract_address"],
                abi=OBNS_ANCHOR_V2_ABI,
            )
            return fallback_contract.functions.getStatus(digest_bytes).call(), False

    @staticmethod
    def _is_contract_decode_error(exc: Exception) -> bool:
        message = str(exc).lower()
        return "could not decode contract function call" in message or "decode" in message and "output_types" in message

    @staticmethod
    def _is_registry_contract() -> bool:
        return get_evm_contract_version() not in {"v2", "anchorv2", "obnsanchorv2"}

    def _contract_abi(self) -> list[dict[str, object]]:
        if self._is_registry_contract():
            return OBNS_REGISTRY_ABI
        return OBNS_ANCHOR_V2_ABI

    def _verification_result(
        self,
        *,
        available: bool,
        verified: bool,
        status: str,
        error_message: str | None = None,
    ) -> dict[str, object]:
        return {
            "available": available,
            "verified": verified,
            "status": status,
            "provider": self.name,
            "network": self.network,
            "error_message": error_message,
        }

    @staticmethod
    def _receipt_get(receipt: object, key: str) -> object | None:
        if isinstance(receipt, dict):
            return receipt.get(key)
        return getattr(receipt, key, None)

    @staticmethod
    def _to_hex(w3: object, value: object) -> str:
        if isinstance(value, bytes):
            return "0x" + value.hex()
        if hasattr(value, "hex"):
            return value.hex()  # type: ignore[no-any-return]
        return w3.to_hex(value)  # type: ignore[attr-defined,no-any-return]


def get_anchoring_provider(name: str | None) -> AnchoringProvider:
    provider_name = (name or "noop").strip().lower()
    if provider_name == "mock":
        return MockAnchoringProvider()
    if provider_name == "evm":
        return EvmAnchoringProvider()
    return NoopAnchoringProvider()