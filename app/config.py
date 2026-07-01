from __future__ import annotations

from pathlib import Path
import re

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent
WORKSPACE_DIR = PROJECT_DIR.parent

DATA_BASE = PROJECT_DIR / "data"
ISSUED_DIR = DATA_BASE / "issued"
BAKED_DIR = DATA_BASE / "baked"
BACKGROUND_IMAGES_DIR = DATA_BASE / "backgrounds"
REGISTRY_DB = DATA_BASE / "registry.db"

ISSUER_TEMPLATE = DATA_BASE / "issuer_template.json"
BADGECLASS_TEMPLATE = DATA_BASE / "badgeclass_template.json"
BADGE_PNG = DATA_BASE / "badge.png"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
DEFAULT_PUBLIC_SCHEME = "https"
DEFAULT_PUBLIC_HOST = "obadgens.example"
DEFAULT_PUBLIC_PORT = 443
DEFAULT_BASE_URL = f"{DEFAULT_PUBLIC_SCHEME}://{DEFAULT_PUBLIC_HOST}"
DEFAULT_SEARCH_PEPPER = "obns-dev-search-pepper"
DEFAULT_AUTH_USERNAME = "admin"
DEFAULT_AUTH_PASSWORD = "admin"
DEFAULT_AUTH_SECRET = "obns-dev-auth-secret-change-me"
DEFAULT_MAX_PNG_UPLOAD_BYTES = 50 * 1024 * 1024
DEFAULT_MAX_CSV_UPLOAD_BYTES = 10 * 1024 * 1024
DEFAULT_MAX_IMAGE_PIXELS = 50_000_000
DEFAULT_ANCHORING_PROVIDER = "mock"
DEFAULT_EVM_NETWORK_LABEL = "hardhat-local"
DEFAULT_EVM_CONFIRMATION_TIMEOUT_SECONDS = 120
DEFAULT_BLOCKCHAIN_VERIFY_PATH = "/blockchain/verify"
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_LOG_FORMAT = "text"
DEFAULT_CORS_ORIGINS = "*"
DEFAULT_RATE_LIMIT_ENABLED = "true"
DEFAULT_RATE_LIMIT_LOGIN_PER_MINUTE = 10
DEFAULT_RATE_LIMIT_UPLOAD_PER_MINUTE = 20
DEFAULT_RATE_LIMIT_REMOTE_VERIFY_PER_MINUTE = 30
MIN_PRODUCTION_PASSWORD_LENGTH = 12
MIN_PRODUCTION_SECRET_LENGTH = 32
EVM_ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")
PRODUCTION_ENV_VALUES = {"prod", "production"}

ROOT_VENV_DIR = WORKSPACE_DIR / ".venv"
PROJECT_VENV_DIR = PROJECT_DIR / ".venv"


def _parse_int(value: object, default: int) -> int:
    if value is None:
        return default
    try:
        return int(str(value).strip())
    except Exception:
        return default


def _parse_optional_int(value: object) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(str(value).strip())
    except Exception:
        return None


def _parse_bool(value: object, default: bool = False) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "oui", "on"}


def _clean_string(value: object, default: str = "") -> str:
    cleaned = str(value or "").strip()
    return cleaned or default


class AppSettings(BaseSettings):
    """Application configuration loaded from environment variables.

    The project historically exposed small `get_*` helpers. They remain below as
    the stable public API while this settings object centralizes parsing,
    defaults and optional `obns.env` loading for production deployments.
    """

    model_config = SettingsConfigDict(
        env_prefix="OBNS_",
        env_file="obns.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    base_url: str = ""
    public_scheme: str = DEFAULT_PUBLIC_SCHEME
    public_host: str = DEFAULT_PUBLIC_HOST
    public_port: int = DEFAULT_PUBLIC_PORT
    search_pepper: str = DEFAULT_SEARCH_PEPPER
    embed_admin_recipient: bool = False
    env: str = "development"
    log_level: str = DEFAULT_LOG_LEVEL
    log_format: str = DEFAULT_LOG_FORMAT
    cors_origins: str = DEFAULT_CORS_ORIGINS
    rate_limit_enabled: bool = True
    rate_limit_login_per_minute: int = DEFAULT_RATE_LIMIT_LOGIN_PER_MINUTE
    rate_limit_upload_per_minute: int = DEFAULT_RATE_LIMIT_UPLOAD_PER_MINUTE
    rate_limit_remote_verify_per_minute: int = DEFAULT_RATE_LIMIT_REMOTE_VERIFY_PER_MINUTE
    auth_username: str = DEFAULT_AUTH_USERNAME
    auth_password: str = DEFAULT_AUTH_PASSWORD
    auth_secret: str = DEFAULT_AUTH_SECRET
    max_png_upload_bytes: int = DEFAULT_MAX_PNG_UPLOAD_BYTES
    max_csv_upload_bytes: int = DEFAULT_MAX_CSV_UPLOAD_BYTES
    max_image_pixels: int = DEFAULT_MAX_IMAGE_PIXELS
    anchoring_provider: str = DEFAULT_ANCHORING_PROVIDER
    evm_rpc_url: str = ""
    evm_chain_id: int | None = None
    evm_contract_address: str = ""
    evm_contract_version: str = "registry"
    blockchain_verify_base_url: str = ""
    evm_private_key: str = ""
    evm_network_label: str = DEFAULT_EVM_NETWORK_LABEL
    evm_explorer_tx_url_template: str = ""
    evm_confirmation_timeout_seconds: int = DEFAULT_EVM_CONFIRMATION_TIMEOUT_SECONDS
    registry_db: Path = Field(default=REGISTRY_DB)

    @field_validator(
        "port",
        "public_port",
        "rate_limit_login_per_minute",
        "rate_limit_upload_per_minute",
        "rate_limit_remote_verify_per_minute",
        "max_png_upload_bytes",
        "max_csv_upload_bytes",
        "max_image_pixels",
        "evm_confirmation_timeout_seconds",
        mode="before",
    )
    @classmethod
    def _coerce_ints(cls, value: object, info):
        defaults = {
            "port": DEFAULT_PORT,
            "public_port": DEFAULT_PUBLIC_PORT,
            "rate_limit_login_per_minute": DEFAULT_RATE_LIMIT_LOGIN_PER_MINUTE,
            "rate_limit_upload_per_minute": DEFAULT_RATE_LIMIT_UPLOAD_PER_MINUTE,
            "rate_limit_remote_verify_per_minute": DEFAULT_RATE_LIMIT_REMOTE_VERIFY_PER_MINUTE,
            "max_png_upload_bytes": DEFAULT_MAX_PNG_UPLOAD_BYTES,
            "max_csv_upload_bytes": DEFAULT_MAX_CSV_UPLOAD_BYTES,
            "max_image_pixels": DEFAULT_MAX_IMAGE_PIXELS,
            "evm_confirmation_timeout_seconds": DEFAULT_EVM_CONFIRMATION_TIMEOUT_SECONDS,
        }
        return _parse_int(value, defaults[info.field_name])

    @field_validator("evm_chain_id", mode="before")
    @classmethod
    def _coerce_optional_int(cls, value: object):
        return _parse_optional_int(value)

    @field_validator("embed_admin_recipient", "rate_limit_enabled", mode="before")
    @classmethod
    def _coerce_bools(cls, value: object, info):
        default = info.field_name == "rate_limit_enabled"
        return _parse_bool(value, default=default)

    @field_validator(
        "host",
        "base_url",
        "public_scheme",
        "public_host",
        "search_pepper",
        "env",
        "log_level",
        "log_format",
        "cors_origins",
        "auth_username",
        "auth_password",
        "auth_secret",
        "anchoring_provider",
        "evm_rpc_url",
        "evm_contract_address",
        "evm_contract_version",
        "blockchain_verify_base_url",
        "evm_private_key",
        "evm_network_label",
        "evm_explorer_tx_url_template",
        mode="before",
    )
    @classmethod
    def _strip_strings(cls, value: object, info):
        defaults = {
            "host": DEFAULT_HOST,
            "public_scheme": DEFAULT_PUBLIC_SCHEME,
            "public_host": DEFAULT_PUBLIC_HOST,
            "search_pepper": DEFAULT_SEARCH_PEPPER,
            "env": "development",
            "log_level": DEFAULT_LOG_LEVEL,
            "log_format": DEFAULT_LOG_FORMAT,
            "cors_origins": DEFAULT_CORS_ORIGINS,
            "auth_username": DEFAULT_AUTH_USERNAME,
            "auth_password": DEFAULT_AUTH_PASSWORD,
            "auth_secret": DEFAULT_AUTH_SECRET,
            "anchoring_provider": DEFAULT_ANCHORING_PROVIDER,
            "evm_contract_version": "registry",
            "evm_network_label": DEFAULT_EVM_NETWORK_LABEL,
        }
        return _clean_string(value, defaults.get(info.field_name, ""))


def get_settings() -> AppSettings:
    """Load settings from the current environment.

    The function intentionally does not cache values because unit tests and CLI
    scripts frequently override `OBNS_*` variables within one Python process.
    """

    return AppSettings()


def get_host() -> str:
    return get_settings().host


def get_port() -> int:
    return get_settings().port


def get_public_base_url() -> str:
    settings = get_settings()
    explicit_base_url = settings.base_url
    if explicit_base_url:
        return explicit_base_url.rstrip("/")

    public_scheme = settings.public_scheme
    public_host = settings.public_host
    port_value = settings.public_port

    is_standard_port = (public_scheme == "http" and port_value == 80) or (
        public_scheme == "https" and port_value == 443
    )
    if is_standard_port:
        return f"{public_scheme}://{public_host}"
    return f"{public_scheme}://{public_host}:{port_value}"


def get_search_pepper() -> str:
    return get_settings().search_pepper


def get_embed_admin_recipient() -> bool:
    """Indique si les données administratives lisibles sont intégrées à l'assertion publique.

    Par défaut, OBadgeNS applique une minimisation RGPD : l'email complet n'est pas
    inscrit dans l'assertion JSON ni dans le PNG baked. Il reste disponible pour
    l'administration locale via SQLite quand il est fourni au moment de l'émission.
    """
    return get_settings().embed_admin_recipient


def get_obns_env() -> str:
    return get_settings().env.lower()


def get_log_level() -> str:
    return get_settings().log_level.upper()


def get_log_format() -> str:
    configured = get_settings().log_format.lower()
    if configured in {"json", "text"}:
        return configured
    return DEFAULT_LOG_FORMAT


def get_cors_origins() -> list[str]:
    """Return allowed CORS origins configured via OBNS_CORS_ORIGINS.

    Development keeps the historical Open Badges validator-friendly wildcard by
    default. Production must explicitly configure one or more trusted origins and
    is validated by `validate_production_security_config` below.
    """

    raw_value = get_settings().cors_origins
    origins = [origin.strip().rstrip("/") for origin in raw_value.split(",") if origin.strip()]
    return origins or [DEFAULT_CORS_ORIGINS]


def get_rate_limit_enabled() -> bool:
    """Return whether in-memory application rate limiting is enabled."""

    return get_settings().rate_limit_enabled


def get_rate_limit_login_per_minute() -> int:
    return max(1, get_settings().rate_limit_login_per_minute)


def get_rate_limit_upload_per_minute() -> int:
    return max(1, get_settings().rate_limit_upload_per_minute)


def get_rate_limit_remote_verify_per_minute() -> int:
    return max(1, get_settings().rate_limit_remote_verify_per_minute)


def is_production_env() -> bool:
    return get_obns_env() in PRODUCTION_ENV_VALUES


def get_auth_username() -> str:
    return get_settings().auth_username


def get_auth_password() -> str:
    return get_settings().auth_password


def get_auth_secret() -> str:
    return get_settings().auth_secret


def get_max_png_upload_bytes() -> int:
    """Taille maximale configurable pour les uploads PNG.

    La valeur par défaut reste volontairement large afin de ne pas bloquer les
    grands PNG métier, comme les attestations ou feuilles de présence hebdomadaires.
    Une valeur <= 0 désactive la limite côté application.
    """
    return get_settings().max_png_upload_bytes


def get_max_csv_upload_bytes() -> int:
    """Taille maximale configurable pour les imports CSV groupés."""
    return get_settings().max_csv_upload_bytes


def get_max_image_pixels() -> int:
    """Nombre maximal configurable de pixels pour éviter les decompression bombs."""
    return get_settings().max_image_pixels


def get_default_anchoring_provider() -> str:
    """Provider d'ancrage utilisé si l'API ne reçoit pas de choix explicite."""
    return get_settings().anchoring_provider.lower()


def get_evm_rpc_url() -> str:
    return get_settings().evm_rpc_url


def get_evm_chain_id() -> int | None:
    return get_settings().evm_chain_id


def get_evm_contract_address() -> str:
    return get_settings().evm_contract_address


def get_evm_contract_version() -> str:
    """Version du contrat EVM cible: registry par défaut, v2 pour compatibilité historique."""
    return get_settings().evm_contract_version.lower()


def get_blockchain_verify_base_url() -> str:
    """URL de base du vérificateur blockchain statique indépendant."""
    configured_url = get_settings().blockchain_verify_base_url.rstrip("/")
    if configured_url:
        return configured_url
    return f"{get_public_base_url().rstrip('/')}{DEFAULT_BLOCKCHAIN_VERIFY_PATH}"


def is_valid_evm_address(address: str) -> bool:
    """Valide le format minimal d'une adresse EVM sans dépendance web3 obligatoire."""
    return bool(EVM_ADDRESS_RE.fullmatch(str(address or "").strip()))


def get_evm_private_key() -> str:
    """Clé privée EVM optionnelle lue depuis l'environnement, jamais loggée."""
    return get_settings().evm_private_key


def get_evm_network_label() -> str:
    return get_settings().evm_network_label


def get_evm_explorer_tx_url_template() -> str:
    """Template optionnel d'URL explorer pour afficher un tx_hash public."""
    return get_settings().evm_explorer_tx_url_template


def get_evm_confirmation_timeout_seconds() -> int:
    timeout = get_settings().evm_confirmation_timeout_seconds
    if timeout <= 0:
        return DEFAULT_EVM_CONFIRMATION_TIMEOUT_SECONDS
    return timeout


def validate_production_security_config() -> None:
    """Refuse les secrets de développement en mode production.

    Le projet peut fonctionner avec des valeurs par défaut en développement local,
    mais une exposition production avec `admin/admin`, un secret de cookie connu ou
    un pepper de recherche par défaut serait dangereuse.
    """
    if not is_production_env():
        return

    if get_auth_password() == DEFAULT_AUTH_PASSWORD:
        raise RuntimeError("OBNS_AUTH_PASSWORD must be changed in production")
    if len(get_auth_password()) < MIN_PRODUCTION_PASSWORD_LENGTH:
        raise RuntimeError("OBNS_AUTH_PASSWORD must be at least 12 characters in production")
    if get_auth_secret() == DEFAULT_AUTH_SECRET:
        raise RuntimeError("OBNS_AUTH_SECRET must be changed in production")
    if len(get_auth_secret()) < MIN_PRODUCTION_SECRET_LENGTH:
        raise RuntimeError("OBNS_AUTH_SECRET must be at least 32 characters in production")
    if get_search_pepper() == DEFAULT_SEARCH_PEPPER:
        raise RuntimeError("OBNS_SEARCH_PEPPER must be changed in production")
    if len(get_search_pepper()) < MIN_PRODUCTION_SECRET_LENGTH:
        raise RuntimeError("OBNS_SEARCH_PEPPER must be at least 32 characters in production")
    if "*" in get_cors_origins():
        raise RuntimeError("OBNS_CORS_ORIGINS must list trusted origins in production")


def get_registry_db_path() -> Path:
    return get_settings().registry_db


def get_preferred_venv_python() -> Path:
    candidates = [
        ROOT_VENV_DIR / "bin" / "python",
        PROJECT_VENV_DIR / "bin" / "python",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]