"""Tests for Safe-related constants and chain configuration.

These tests verify that the SDK is configured correctly for Monad networks only:
- Monad Testnet (chain_id=10143)
- Monad Mainnet (chain_id=143)
"""

import os

import pytest

from lume_market_maker.constants import (
    DEV_CONFIG,
    MONAD_MAINNET_CHAIN_ID,
    MONAD_TESTNET_CHAIN_ID,
    PROD_CONFIG,
    LumeEnvConfig,
    get_config_with_env_overrides,
    get_default_config,
    get_lume_env,
)


class TestMonadChainIds:
    """Tests to verify Monad chain ID configuration."""

    def test_monad_testnet_chain_id_constant(self):
        """Test MONAD_TESTNET_CHAIN_ID is 10143."""
        assert MONAD_TESTNET_CHAIN_ID == 10143

    def test_monad_mainnet_chain_id_constant(self):
        """Test MONAD_MAINNET_CHAIN_ID is 143."""
        assert MONAD_MAINNET_CHAIN_ID == 143

    def test_dev_config_is_monad_testnet(self):
        """Test DEV_CONFIG uses Monad Testnet chain ID (10143)."""
        assert DEV_CONFIG.chain_id == MONAD_TESTNET_CHAIN_ID, "DEV should use Monad Testnet (10143)"

    def test_prod_config_is_monad_mainnet(self):
        """Test PROD_CONFIG uses Monad Mainnet chain ID (143)."""
        assert PROD_CONFIG.chain_id == MONAD_MAINNET_CHAIN_ID, "PROD should use Monad Mainnet (143)"

    def test_only_monad_chains_supported(self):
        """Test that only Monad chain IDs are configured."""
        valid_monad_chains = {MONAD_TESTNET_CHAIN_ID, MONAD_MAINNET_CHAIN_ID}

        assert DEV_CONFIG.chain_id in valid_monad_chains, (
            f"DEV chain_id {DEV_CONFIG.chain_id} is not a valid Monad chain"
        )
        assert PROD_CONFIG.chain_id in valid_monad_chains, (
            f"PROD chain_id {PROD_CONFIG.chain_id} is not a valid Monad chain"
        )

    def test_no_ethereum_mainnet(self):
        """Test that Ethereum mainnet (chain_id=1) is not used."""
        assert DEV_CONFIG.chain_id != 1, "DEV should not use Ethereum mainnet"
        assert PROD_CONFIG.chain_id != 1, "PROD should not use Ethereum mainnet"

    def test_no_polygon(self):
        """Test that Polygon (chain_id=137) is not used."""
        assert DEV_CONFIG.chain_id != 137, "DEV should not use Polygon"
        assert PROD_CONFIG.chain_id != 137, "PROD should not use Polygon"


class TestLumeEnvConfig:
    """Tests for LumeEnvConfig dataclass."""

    def test_config_has_safe_fields(self):
        """Test LumeEnvConfig has all Safe-related fields."""
        config = DEV_CONFIG

        # Verify Safe-related fields exist
        assert hasattr(config, "ctf_address")
        assert hasattr(config, "usdc_address")
        assert hasattr(config, "safe_proxy_factory")
        assert hasattr(config, "safe_multisend")
        assert hasattr(config, "safe_singleton")

    def test_dev_config_has_valid_addresses(self):
        """Test DEV_CONFIG has non-zero Safe addresses."""
        zero_address = "0x0000000000000000000000000000000000000000"

        assert DEV_CONFIG.ctf_address != zero_address, "CTF address should be set"
        assert DEV_CONFIG.usdc_address != zero_address, "USDC address should be set"
        assert DEV_CONFIG.safe_proxy_factory != zero_address, "Safe Proxy Factory should be set"
        assert DEV_CONFIG.safe_multisend != zero_address, "Safe MultiSend should be set"
        assert DEV_CONFIG.safe_singleton != zero_address, "Safe Singleton should be set"

    def test_dev_config_addresses_are_checksummed(self):
        """Test DEV_CONFIG addresses are valid checksummed addresses."""
        from web3 import Web3

        addresses = [
            DEV_CONFIG.ctf_address,
            DEV_CONFIG.usdc_address,
            DEV_CONFIG.safe_proxy_factory,
            DEV_CONFIG.safe_multisend,
            DEV_CONFIG.safe_singleton,
        ]

        for addr in addresses:
            assert addr.startswith("0x"), f"Address {addr} should start with 0x"
            assert len(addr) == 42, f"Address {addr} should be 42 chars"
            assert Web3.is_checksum_address(addr), f"Address {addr} should be checksummed"

    def test_config_is_frozen(self):
        """Test LumeEnvConfig is immutable."""
        with pytest.raises(AttributeError):
            DEV_CONFIG.chain_id = 1


class TestEnvironmentSelection:
    """Tests for environment selection logic."""

    def test_default_env_is_dev(self, monkeypatch):
        """Test default environment is 'dev' when LUME_ENV is not set."""
        monkeypatch.delenv("LUME_ENV", raising=False)
        assert get_lume_env() == "dev"

    def test_dev_env_selection(self, monkeypatch):
        """Test LUME_ENV=dev selects dev config."""
        monkeypatch.setenv("LUME_ENV", "dev")
        assert get_lume_env() == "dev"
        config = get_default_config()
        assert config.chain_id == 10143  # Monad Testnet

    def test_prod_env_selection(self, monkeypatch):
        """Test LUME_ENV=prod selects prod config."""
        monkeypatch.setenv("LUME_ENV", "prod")
        assert get_lume_env() == "prod"
        config = get_default_config()
        assert config.chain_id == 143  # Monad Mainnet

    def test_invalid_env_raises(self, monkeypatch):
        """Test invalid LUME_ENV raises ValueError."""
        monkeypatch.setenv("LUME_ENV", "invalid")
        with pytest.raises(ValueError, match="Invalid LUME_ENV"):
            get_lume_env()

    def test_env_case_insensitive(self, monkeypatch):
        """Test LUME_ENV is case insensitive."""
        for env_value in ["DEV", "Dev", "dEv"]:
            monkeypatch.setenv("LUME_ENV", env_value)
            assert get_lume_env() == "dev"

        for env_value in ["PROD", "Prod", "pRoD"]:
            monkeypatch.setenv("LUME_ENV", env_value)
            assert get_lume_env() == "prod"


class TestConfigOverrides:
    """Tests for environment variable overrides."""

    def test_chain_id_override(self, monkeypatch):
        """Test LUME_CHAIN_ID overrides default chain ID."""
        monkeypatch.setenv("LUME_ENV", "dev")
        monkeypatch.setenv("LUME_CHAIN_ID", "143")

        config = get_config_with_env_overrides()
        assert config.chain_id == 143

    def test_api_url_override(self, monkeypatch):
        """Test LUME_API_URL overrides default API URL."""
        monkeypatch.setenv("LUME_ENV", "dev")
        monkeypatch.setenv("LUME_API_URL", "https://custom-api.example.com")

        config = get_config_with_env_overrides()
        assert config.api_url == "https://custom-api.example.com"

    def test_ctf_exchange_override(self, monkeypatch):
        """Test LUME_CTF_EXCHANGE_ADDRESS overrides default."""
        monkeypatch.setenv("LUME_ENV", "dev")
        custom_address = "0x1234567890123456789012345678901234567890"
        monkeypatch.setenv("LUME_CTF_EXCHANGE_ADDRESS", custom_address)

        config = get_config_with_env_overrides()
        assert config.ctf_exchange_address == custom_address

    def test_invalid_chain_id_raises(self, monkeypatch):
        """Test invalid LUME_CHAIN_ID raises ValueError."""
        monkeypatch.setenv("LUME_ENV", "dev")
        monkeypatch.setenv("LUME_CHAIN_ID", "not_a_number")

        with pytest.raises(ValueError, match="Invalid LUME_CHAIN_ID"):
            get_config_with_env_overrides()


class TestDevConfigAddresses:
    """Tests for specific DEV config addresses (Monad Testnet)."""

    def test_ctf_address(self):
        """Test CTF contract address for Monad Testnet."""
        assert DEV_CONFIG.ctf_address == "0x27c495e778386b57e9e9F309f4cF99DFc3103e1F"

    def test_usdc_address(self):
        """Test Mock USDC token address for Monad Testnet."""
        assert DEV_CONFIG.usdc_address == "0xA7816f47886d9dB9bD41160b9D22764383b0D2E3"

    def test_safe_proxy_factory_address(self):
        """Test Safe Proxy Factory address for Monad Testnet."""
        assert DEV_CONFIG.safe_proxy_factory == "0xc40AFFB1198b02859E4418C0E0dd210132315940"

    def test_safe_multisend_address(self):
        """Test Safe MultiSend address for Monad Testnet."""
        assert DEV_CONFIG.safe_multisend == "0x38869bf66a61cF6bDB996A6aE40D5853Fd43B526"

    def test_safe_singleton_address(self):
        """Test Safe Singleton address for Monad Testnet."""
        assert DEV_CONFIG.safe_singleton == "0xfb1bffC9d739B8D520DaF37dF666da4C687191EA"

    def test_ctf_exchange_address(self):
        """Test CTF Exchange address for Monad Testnet."""
        assert DEV_CONFIG.ctf_exchange_address == "0x4fEa4E2B6B90f8940ff9A5C7dd75c1299584522D"

    def test_negrisk_adapter_address(self):
        """Test NegRisk Adapter address for Monad Testnet."""
        assert DEV_CONFIG.negrisk_adapter_address == "0xE32fa525d3c6Bda1e248E7b09C3A41Ce7dAc36A5"

    def test_negrisk_exchange_address(self):
        """Test NegRisk CTF Exchange address for Monad Testnet."""
        assert DEV_CONFIG.negrisk_exchange_address == "0x2cCE4F55DAcab307b48D4d8C1139F1425cCF6759"

    def test_lume_operator_address(self):
        """Test Lume Operator address for Monad Testnet."""
        assert DEV_CONFIG.lume_operator_address == "0x746234332A61A6297B52f7a72511F88a814ba4A9"


class TestLegacyExports:
    """Tests for legacy constant exports."""

    def test_legacy_exports_available(self, monkeypatch):
        """Test legacy constants are exported from the module."""
        # Set env to dev before importing to ensure consistent state
        monkeypatch.setenv("LUME_ENV", "dev")

        from lume_market_maker.constants import (
            CTF_ADDRESS,
            CTF_EXCHANGE_ADDRESS,
            SAFE_MULTISEND,
            SAFE_PROXY_FACTORY,
            SAFE_SINGLETON,
            USDC_ADDRESS,
        )

        # These should be strings (addresses)
        assert isinstance(CTF_ADDRESS, str)
        assert isinstance(USDC_ADDRESS, str)
        assert isinstance(SAFE_PROXY_FACTORY, str)
        assert isinstance(SAFE_MULTISEND, str)
        assert isinstance(SAFE_SINGLETON, str)
        assert isinstance(CTF_EXCHANGE_ADDRESS, str)
