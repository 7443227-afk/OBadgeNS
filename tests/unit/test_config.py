from __future__ import annotations

from app import config
import pytest


def test_explicit_base_url_wins_over_internal_port(monkeypatch):
    monkeypatch.setenv("OBNS_BASE_URL", "https://obadgens.example/")
    monkeypatch.setenv("OBNS_PORT", "8000")

    assert config.get_public_base_url() == "https://obadgens.example"


def test_default_public_base_url_uses_https_without_internal_port(monkeypatch):
    monkeypatch.delenv("OBNS_BASE_URL", raising=False)
    monkeypatch.delenv("OBNS_PUBLIC_SCHEME", raising=False)
    monkeypatch.delenv("OBNS_PUBLIC_HOST", raising=False)
    monkeypatch.delenv("OBNS_PUBLIC_PORT", raising=False)
    monkeypatch.setenv("OBNS_PORT", "8000")

    assert config.get_public_base_url() == "https://obadgens.example"


def test_standard_https_public_port_is_omitted(monkeypatch):
    monkeypatch.delenv("OBNS_BASE_URL", raising=False)
    monkeypatch.setenv("OBNS_PUBLIC_SCHEME", "https")
    monkeypatch.setenv("OBNS_PUBLIC_HOST", "obadgens.example")
    monkeypatch.setenv("OBNS_PUBLIC_PORT", "443")
    monkeypatch.setenv("OBNS_PORT", "8000")

    assert config.get_public_base_url() == "https://obadgens.example"


def test_non_standard_public_port_is_preserved(monkeypatch):
    monkeypatch.delenv("OBNS_BASE_URL", raising=False)
    monkeypatch.setenv("OBNS_PUBLIC_SCHEME", "https")
    monkeypatch.setenv("OBNS_PUBLIC_HOST", "obadgens.example")
    monkeypatch.setenv("OBNS_PUBLIC_PORT", "8443")

    assert config.get_public_base_url() == "https://obadgens.example:8443"


def test_development_env_allows_default_security_values(monkeypatch):
    monkeypatch.delenv("OBNS_ENV", raising=False)
    monkeypatch.delenv("OBNS_AUTH_PASSWORD", raising=False)
    monkeypatch.delenv("OBNS_AUTH_SECRET", raising=False)
    monkeypatch.delenv("OBNS_SEARCH_PEPPER", raising=False)

    config.validate_production_security_config()


def test_production_env_rejects_default_auth_password(monkeypatch):
    monkeypatch.setenv("OBNS_ENV", "production")
    monkeypatch.setenv("OBNS_AUTH_PASSWORD", config.DEFAULT_AUTH_PASSWORD)
    monkeypatch.setenv("OBNS_AUTH_SECRET", "strong-test-secret")
    monkeypatch.setenv("OBNS_SEARCH_PEPPER", "strong-test-pepper")

    with pytest.raises(RuntimeError, match="OBNS_AUTH_PASSWORD"):
        config.validate_production_security_config()


def test_production_env_rejects_default_auth_secret(monkeypatch):
    monkeypatch.setenv("OBNS_ENV", "production")
    monkeypatch.setenv("OBNS_AUTH_PASSWORD", "strong-test-password")
    monkeypatch.setenv("OBNS_AUTH_SECRET", config.DEFAULT_AUTH_SECRET)
    monkeypatch.setenv("OBNS_SEARCH_PEPPER", "strong-test-pepper")

    with pytest.raises(RuntimeError, match="OBNS_AUTH_SECRET"):
        config.validate_production_security_config()


def test_production_env_rejects_default_search_pepper(monkeypatch):
    monkeypatch.setenv("OBNS_ENV", "production")
    monkeypatch.setenv("OBNS_AUTH_PASSWORD", "strong-test-password")
    monkeypatch.setenv("OBNS_AUTH_SECRET", "strong-test-secret-with-at-least-32-chars")
    monkeypatch.setenv("OBNS_SEARCH_PEPPER", config.DEFAULT_SEARCH_PEPPER)
    monkeypatch.setenv("OBNS_CORS_ORIGINS", "https://admin.example.test")

    with pytest.raises(RuntimeError, match="OBNS_SEARCH_PEPPER"):
        config.validate_production_security_config()


def test_cors_origins_default_to_wildcard_for_development(monkeypatch):
    monkeypatch.delenv("OBNS_CORS_ORIGINS", raising=False)

    assert config.get_cors_origins() == ["*"]


def test_cors_origins_parse_comma_separated_values(monkeypatch):
    monkeypatch.setenv("OBNS_CORS_ORIGINS", " https://admin.example.test/, https://validator.example.test ")

    assert config.get_cors_origins() == ["https://admin.example.test", "https://validator.example.test"]


def test_rate_limit_config_defaults_and_overrides(monkeypatch):
    monkeypatch.delenv("OBNS_RATE_LIMIT_ENABLED", raising=False)
    monkeypatch.delenv("OBNS_RATE_LIMIT_LOGIN_PER_MINUTE", raising=False)
    monkeypatch.delenv("OBNS_RATE_LIMIT_UPLOAD_PER_MINUTE", raising=False)
    monkeypatch.delenv("OBNS_RATE_LIMIT_REMOTE_VERIFY_PER_MINUTE", raising=False)

    assert config.get_rate_limit_enabled() is True
    assert config.get_rate_limit_login_per_minute() == config.DEFAULT_RATE_LIMIT_LOGIN_PER_MINUTE
    assert config.get_rate_limit_upload_per_minute() == config.DEFAULT_RATE_LIMIT_UPLOAD_PER_MINUTE
    assert config.get_rate_limit_remote_verify_per_minute() == config.DEFAULT_RATE_LIMIT_REMOTE_VERIFY_PER_MINUTE

    monkeypatch.setenv("OBNS_RATE_LIMIT_ENABLED", "false")
    monkeypatch.setenv("OBNS_RATE_LIMIT_LOGIN_PER_MINUTE", "2")
    monkeypatch.setenv("OBNS_RATE_LIMIT_UPLOAD_PER_MINUTE", "3")
    monkeypatch.setenv("OBNS_RATE_LIMIT_REMOTE_VERIFY_PER_MINUTE", "4")

    assert config.get_rate_limit_enabled() is False
    assert config.get_rate_limit_login_per_minute() == 2
    assert config.get_rate_limit_upload_per_minute() == 3
    assert config.get_rate_limit_remote_verify_per_minute() == 4


def test_rate_limit_config_clamps_invalid_limits(monkeypatch):
    monkeypatch.setenv("OBNS_RATE_LIMIT_LOGIN_PER_MINUTE", "0")
    monkeypatch.setenv("OBNS_RATE_LIMIT_UPLOAD_PER_MINUTE", "-5")
    monkeypatch.setenv("OBNS_RATE_LIMIT_REMOTE_VERIFY_PER_MINUTE", "not-an-int")

    assert config.get_rate_limit_login_per_minute() == 1
    assert config.get_rate_limit_upload_per_minute() == 1
    assert config.get_rate_limit_remote_verify_per_minute() == config.DEFAULT_RATE_LIMIT_REMOTE_VERIFY_PER_MINUTE



def test_production_env_rejects_wildcard_cors(monkeypatch):
    monkeypatch.setenv("OBNS_ENV", "production")
    monkeypatch.setenv("OBNS_AUTH_PASSWORD", "strong-test-password")
    monkeypatch.setenv("OBNS_AUTH_SECRET", "strong-test-secret-with-at-least-32-chars")
    monkeypatch.setenv("OBNS_SEARCH_PEPPER", "strong-test-pepper-with-at-least-32-chars")
    monkeypatch.setenv("OBNS_CORS_ORIGINS", "*")

    with pytest.raises(RuntimeError, match="OBNS_CORS_ORIGINS"):
        config.validate_production_security_config()


def test_production_env_rejects_short_auth_password(monkeypatch):
    monkeypatch.setenv("OBNS_ENV", "production")
    monkeypatch.setenv("OBNS_AUTH_PASSWORD", "too-short")
    monkeypatch.setenv("OBNS_AUTH_SECRET", "strong-test-secret-with-at-least-32-chars")
    monkeypatch.setenv("OBNS_SEARCH_PEPPER", "strong-test-pepper-with-at-least-32-chars")
    monkeypatch.setenv("OBNS_CORS_ORIGINS", "https://admin.example.test")

    with pytest.raises(RuntimeError, match="at least 12 characters"):
        config.validate_production_security_config()


def test_production_env_rejects_short_auth_secret(monkeypatch):
    monkeypatch.setenv("OBNS_ENV", "production")
    monkeypatch.setenv("OBNS_AUTH_PASSWORD", "strong-test-password")
    monkeypatch.setenv("OBNS_AUTH_SECRET", "short-secret")
    monkeypatch.setenv("OBNS_SEARCH_PEPPER", "strong-test-pepper-with-at-least-32-chars")
    monkeypatch.setenv("OBNS_CORS_ORIGINS", "https://admin.example.test")

    with pytest.raises(RuntimeError, match="at least 32 characters"):
        config.validate_production_security_config()


def test_production_env_rejects_short_search_pepper(monkeypatch):
    monkeypatch.setenv("OBNS_ENV", "production")
    monkeypatch.setenv("OBNS_AUTH_PASSWORD", "strong-test-password")
    monkeypatch.setenv("OBNS_AUTH_SECRET", "strong-test-secret-with-at-least-32-chars")
    monkeypatch.setenv("OBNS_SEARCH_PEPPER", "short-pepper")
    monkeypatch.setenv("OBNS_CORS_ORIGINS", "https://admin.example.test")

    with pytest.raises(RuntimeError, match="OBNS_SEARCH_PEPPER.*at least 32 characters"):
        config.validate_production_security_config()


def test_production_env_accepts_non_default_security_values(monkeypatch):
    monkeypatch.setenv("OBNS_ENV", "production")
    monkeypatch.setenv("OBNS_AUTH_PASSWORD", "strong-test-password")
    monkeypatch.setenv("OBNS_AUTH_SECRET", "strong-test-secret-with-at-least-32-chars")
    monkeypatch.setenv("OBNS_SEARCH_PEPPER", "strong-test-pepper-with-at-least-32-chars")
    monkeypatch.setenv("OBNS_CORS_ORIGINS", "https://admin.example.test,https://validator.example.test")

    config.validate_production_security_config()


def test_settings_object_reads_environment_with_pydantic_settings(monkeypatch):
    monkeypatch.setenv("OBNS_HOST", " 0.0.0.0 ")
    monkeypatch.setenv("OBNS_PORT", "9000")
    monkeypatch.setenv("OBNS_RATE_LIMIT_ENABLED", "no")
    monkeypatch.setenv("OBNS_REGISTRY_DB", "/tmp/obns-test-registry.db")

    settings = config.get_settings()

    assert settings.host == "0.0.0.0"
    assert settings.port == 9000
    assert settings.rate_limit_enabled is False
    assert settings.registry_db.as_posix() == "/tmp/obns-test-registry.db"


def test_upload_limits_can_be_overridden(monkeypatch):
    monkeypatch.setenv("OBNS_MAX_PNG_UPLOAD_BYTES", "104857600")
    monkeypatch.setenv("OBNS_MAX_CSV_UPLOAD_BYTES", "20971520")
    monkeypatch.setenv("OBNS_MAX_IMAGE_PIXELS", "100000000")

    assert config.get_max_png_upload_bytes() == 104857600
    assert config.get_max_csv_upload_bytes() == 20971520
    assert config.get_max_image_pixels() == 100000000


def test_upload_limits_fallback_to_large_defaults(monkeypatch):
    monkeypatch.delenv("OBNS_MAX_PNG_UPLOAD_BYTES", raising=False)
    monkeypatch.delenv("OBNS_MAX_CSV_UPLOAD_BYTES", raising=False)
    monkeypatch.delenv("OBNS_MAX_IMAGE_PIXELS", raising=False)

    assert config.get_max_png_upload_bytes() == config.DEFAULT_MAX_PNG_UPLOAD_BYTES
    assert config.get_max_csv_upload_bytes() == config.DEFAULT_MAX_CSV_UPLOAD_BYTES
    assert config.get_max_image_pixels() == config.DEFAULT_MAX_IMAGE_PIXELS


def test_evm_config_defaults_keep_blockchain_optional(monkeypatch):
    monkeypatch.delenv("OBNS_ANCHORING_PROVIDER", raising=False)
    monkeypatch.delenv("OBNS_EVM_RPC_URL", raising=False)
    monkeypatch.delenv("OBNS_EVM_CHAIN_ID", raising=False)
    monkeypatch.delenv("OBNS_EVM_CONTRACT_ADDRESS", raising=False)
    monkeypatch.delenv("OBNS_EVM_CONTRACT_VERSION", raising=False)
    monkeypatch.delenv("OBNS_BLOCKCHAIN_VERIFY_BASE_URL", raising=False)
    monkeypatch.delenv("OBNS_EVM_PRIVATE_KEY", raising=False)
    monkeypatch.delenv("OBNS_EVM_NETWORK_LABEL", raising=False)
    monkeypatch.delenv("OBNS_EVM_EXPLORER_TX_URL_TEMPLATE", raising=False)
    monkeypatch.delenv("OBNS_EVM_CONFIRMATION_TIMEOUT_SECONDS", raising=False)

    assert config.get_default_anchoring_provider() == "mock"
    assert config.get_evm_rpc_url() == ""
    assert config.get_evm_chain_id() is None
    assert config.get_evm_contract_address() == ""
    assert config.get_evm_contract_version() == "registry"
    assert config.get_blockchain_verify_base_url() == "https://obadgens.example/blockchain/verify"
    assert config.get_evm_private_key() == ""
    assert config.get_evm_network_label() == "hardhat-local"
    assert config.get_evm_explorer_tx_url_template() == ""
    assert config.get_evm_confirmation_timeout_seconds() == 120


def test_evm_config_can_be_overridden(monkeypatch):
    monkeypatch.setenv("OBNS_ANCHORING_PROVIDER", " evm ")
    monkeypatch.setenv("OBNS_EVM_RPC_URL", " http://127.0.0.1:8545 ")
    monkeypatch.setenv("OBNS_EVM_CHAIN_ID", "31337")
    monkeypatch.setenv("OBNS_EVM_CONTRACT_ADDRESS", " 0x0000000000000000000000000000000000000001 ")
    monkeypatch.setenv("OBNS_EVM_CONTRACT_VERSION", " v2 ")
    monkeypatch.setenv("OBNS_BLOCKCHAIN_VERIFY_BASE_URL", " https://verify.example.test/ ")
    monkeypatch.setenv("OBNS_EVM_PRIVATE_KEY", " 0xabc ")
    monkeypatch.setenv("OBNS_EVM_NETWORK_LABEL", " hardhat-test ")
    monkeypatch.setenv("OBNS_EVM_EXPLORER_TX_URL_TEMPLATE", " https://explorer.test/tx/{tx_hash} ")
    monkeypatch.setenv("OBNS_EVM_CONFIRMATION_TIMEOUT_SECONDS", "30")

    assert config.get_default_anchoring_provider() == "evm"
    assert config.get_evm_rpc_url() == "http://127.0.0.1:8545"
    assert config.get_evm_chain_id() == 31337
    assert config.get_evm_contract_address() == "0x0000000000000000000000000000000000000001"
    assert config.get_evm_contract_version() == "v2"
    assert config.get_blockchain_verify_base_url() == "https://verify.example.test"
    assert config.get_evm_private_key() == "0xabc"
    assert config.get_evm_network_label() == "hardhat-test"
    assert config.get_evm_explorer_tx_url_template() == "https://explorer.test/tx/{tx_hash}"
    assert config.get_evm_confirmation_timeout_seconds() == 30


def test_evm_chain_id_invalid_returns_none(monkeypatch):
    monkeypatch.setenv("OBNS_EVM_CHAIN_ID", "not-an-int")

    assert config.get_evm_chain_id() is None


def test_evm_contract_address_validation_is_format_only():
    assert config.is_valid_evm_address("0x0000000000000000000000000000000000000001") is True
    assert config.is_valid_evm_address("0xABCDEFabcdefABCDEFabcdefABCDEFabcdefABCD") is True
    assert config.is_valid_evm_address("") is False
    assert config.is_valid_evm_address("0x1234") is False
    assert config.is_valid_evm_address("not-an-address") is False
    assert config.is_valid_evm_address("javascript:alert(1)") is False


def test_evm_confirmation_timeout_invalid_or_non_positive_uses_default(monkeypatch):
    monkeypatch.setenv("OBNS_EVM_CONFIRMATION_TIMEOUT_SECONDS", "0")
    assert config.get_evm_confirmation_timeout_seconds() == config.DEFAULT_EVM_CONFIRMATION_TIMEOUT_SECONDS

    monkeypatch.setenv("OBNS_EVM_CONFIRMATION_TIMEOUT_SECONDS", "-10")
    assert config.get_evm_confirmation_timeout_seconds() == config.DEFAULT_EVM_CONFIRMATION_TIMEOUT_SECONDS

    monkeypatch.setenv("OBNS_EVM_CONFIRMATION_TIMEOUT_SECONDS", "not-an-int")
    assert config.get_evm_confirmation_timeout_seconds() == config.DEFAULT_EVM_CONFIRMATION_TIMEOUT_SECONDS
