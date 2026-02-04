"""Tests for SafeWalletManager class."""

from unittest.mock import MagicMock, patch

import pytest
from eth_account import Account

from lume_market_maker.safe.errors import SafeNotDeployedError, SafeWalletError
from lume_market_maker.safe.wallet_manager import SafeWalletManager


# Test private key (DO NOT USE IN PRODUCTION)
TEST_PRIVATE_KEY = "0x" + "1" * 64
TEST_RPC_URL = "http://localhost:8545"


@pytest.fixture
def test_account():
    """Create a test account."""
    return Account.from_key(TEST_PRIVATE_KEY)


@pytest.fixture
def mock_web3():
    """Create a mock Web3 instance."""
    with patch("lume_market_maker.safe.wallet_manager.Web3") as mock:
        mock_instance = MagicMock()
        mock.HTTPProvider.return_value = MagicMock()
        mock.return_value = mock_instance

        # Mock static methods
        mock.to_checksum_address = lambda x: x if x.startswith("0x") else f"0x{x}"
        mock.keccak = lambda x: b"\x12\x34" * 16  # 32 bytes

        yield mock, mock_instance


class TestSafeWalletManagerInit:
    """Tests for SafeWalletManager initialization."""

    def test_init_with_0x_prefix(self, mock_web3):
        """Test initialization with private key that has 0x prefix."""
        mock_cls, mock_instance = mock_web3
        mock_instance.eth.contract.return_value = MagicMock()

        manager = SafeWalletManager(
            private_key=TEST_PRIVATE_KEY,
            rpc_url=TEST_RPC_URL,
        )
        assert manager.account is not None

    def test_init_without_0x_prefix(self, mock_web3):
        """Test initialization with private key without 0x prefix."""
        mock_cls, mock_instance = mock_web3
        mock_instance.eth.contract.return_value = MagicMock()

        manager = SafeWalletManager(
            private_key="1" * 64,  # No 0x prefix
            rpc_url=TEST_RPC_URL,
        )
        assert manager.account is not None

    def test_init_uses_config_defaults(self, mock_web3, monkeypatch):
        """Test initialization uses config defaults when not provided."""
        monkeypatch.setenv("LUME_ENV", "dev")
        mock_cls, mock_instance = mock_web3
        mock_instance.eth.contract.return_value = MagicMock()

        manager = SafeWalletManager(
            private_key=TEST_PRIVATE_KEY,
            rpc_url=TEST_RPC_URL,
        )

        # Should use DEV_CONFIG defaults
        assert manager.chain_id == 10143  # Monad Testnet

    def test_init_with_custom_addresses(self, mock_web3):
        """Test initialization with custom factory address and chain ID."""
        mock_cls, mock_instance = mock_web3
        mock_instance.eth.contract.return_value = MagicMock()

        custom_factory = "0x1111111111111111111111111111111111111111"

        manager = SafeWalletManager(
            private_key=TEST_PRIVATE_KEY,
            rpc_url=TEST_RPC_URL,
            factory_address=custom_factory,
            chain_id=1,
        )

        assert manager.factory_address == custom_factory
        assert manager.chain_id == 1


class TestIsSafeDeployed:
    """Tests for is_safe_deployed method."""

    def test_safe_deployed_returns_true(self, mock_web3):
        """Test returns True when Safe has code."""
        mock_cls, mock_instance = mock_web3
        mock_instance.eth.contract.return_value = MagicMock()
        mock_instance.eth.get_code.return_value = b"\x60\x80\x60\x40"  # Some bytecode

        manager = SafeWalletManager(
            private_key=TEST_PRIVATE_KEY,
            rpc_url=TEST_RPC_URL,
        )

        result = manager.is_safe_deployed("0x1234567890123456789012345678901234567890")
        assert result is True

    def test_safe_not_deployed_returns_false(self, mock_web3):
        """Test returns False when Safe has no code."""
        mock_cls, mock_instance = mock_web3
        mock_instance.eth.contract.return_value = MagicMock()
        mock_instance.eth.get_code.return_value = b""  # No bytecode

        manager = SafeWalletManager(
            private_key=TEST_PRIVATE_KEY,
            rpc_url=TEST_RPC_URL,
        )

        result = manager.is_safe_deployed("0x1234567890123456789012345678901234567890")
        assert result is False


class TestGetSafeInfo:
    """Tests for get_safe_info method."""

    def test_get_safe_info_deployed(self, mock_web3):
        """Test get_safe_info for deployed Safe."""
        mock_cls, mock_instance = mock_web3
        mock_contract = MagicMock()
        mock_instance.eth.contract.return_value = mock_contract
        mock_instance.eth.get_code.return_value = b"\x60\x80"  # Has code

        # Mock Safe contract functions
        mock_contract.functions.getOwners.return_value.call.return_value = [
            "0x1234567890123456789012345678901234567890"
        ]
        mock_contract.functions.getThreshold.return_value.call.return_value = 1
        mock_contract.functions.nonce.return_value.call.return_value = 5

        manager = SafeWalletManager(
            private_key=TEST_PRIVATE_KEY,
            rpc_url=TEST_RPC_URL,
        )

        safe_address = "0xABCD567890123456789012345678901234567890"
        info = manager.get_safe_info(safe_address)

        assert info["address"] == safe_address
        assert len(info["owners"]) == 1
        assert info["threshold"] == 1
        assert info["nonce"] == 5

    def test_get_safe_info_not_deployed_raises(self, mock_web3):
        """Test get_safe_info raises for non-deployed Safe."""
        mock_cls, mock_instance = mock_web3
        mock_instance.eth.contract.return_value = MagicMock()
        mock_instance.eth.get_code.return_value = b""  # No code

        manager = SafeWalletManager(
            private_key=TEST_PRIVATE_KEY,
            rpc_url=TEST_RPC_URL,
        )

        with pytest.raises(SafeNotDeployedError):
            manager.get_safe_info("0x1234567890123456789012345678901234567890")


class TestCreateSafeWallet:
    """Tests for create_safe_wallet method."""

    def test_create_returns_existing_if_deployed(self, mock_web3):
        """Test create_safe_wallet returns existing address if already deployed."""
        mock_cls, mock_instance = mock_web3
        mock_contract = MagicMock()
        mock_instance.eth.contract.return_value = mock_contract
        mock_instance.eth.get_code.return_value = b"\x60\x80"  # Has code

        # Mock factory functions
        mock_contract.functions.proxyCreationCode.return_value.call.return_value = (
            b"\x60\x80" * 100
        )
        mock_contract.encode_abi.return_value = "0x1234"

        manager = SafeWalletManager(
            private_key=TEST_PRIVATE_KEY,
            rpc_url=TEST_RPC_URL,
        )

        # Compute expected address first
        with patch.object(manager, "compute_safe_address") as mock_compute:
            mock_compute.return_value = "0xPredictedAddress"
            result = manager.create_safe_wallet()

            # Should return the computed address without deploying
            assert result == "0xPredictedAddress"


class TestComputeSafeAddress:
    """Tests for compute_safe_address method."""

    def test_compute_address_deterministic(self, mock_web3):
        """Test compute_safe_address is deterministic."""
        mock_cls, mock_instance = mock_web3
        mock_contract = MagicMock()
        mock_instance.eth.contract.return_value = mock_contract

        # Mock proxyCreationCode
        mock_contract.functions.proxyCreationCode.return_value.call.return_value = (
            b"\x60\x80" * 50
        )
        mock_contract.encode_abi.return_value = b"\x01\x02\x03"

        manager = SafeWalletManager(
            private_key=TEST_PRIVATE_KEY,
            rpc_url=TEST_RPC_URL,
        )

        # Call twice should return same address
        addr1 = manager.compute_safe_address()
        addr2 = manager.compute_safe_address()

        assert addr1 == addr2

    def test_compute_address_for_different_owners(self, mock_web3):
        """Test compute_safe_address returns factory result for owner."""
        mock_cls, mock_instance = mock_web3
        mock_contract = MagicMock()
        mock_instance.eth.contract.return_value = mock_contract

        # Mock computeProxyAddress to return different addresses for different owners
        mock_contract.functions.computeProxyAddress.return_value.call.side_effect = [
            "0xAAAA111111111111111111111111111111111111",
            "0xBBBB222222222222222222222222222222222222",
        ]

        manager = SafeWalletManager(
            private_key=TEST_PRIVATE_KEY,
            rpc_url=TEST_RPC_URL,
        )

        owner1 = "0x1111111111111111111111111111111111111111"
        owner2 = "0x2222222222222222222222222222222222222222"

        addr1 = manager.compute_safe_address(owner1)
        addr2 = manager.compute_safe_address(owner2)

        # Different owners should get different addresses
        assert addr1 != addr2
        assert addr1 == "0xAAAA111111111111111111111111111111111111"
        assert addr2 == "0xBBBB222222222222222222222222222222222222"


class TestEIP712Signature:
    """Tests for EIP-712 signature generation."""

    def test_build_eip712_signature_returns_tuple(self, mock_web3):
        """Test _build_eip712_signature returns (v, r, s) tuple."""
        mock_cls, mock_instance = mock_web3
        mock_instance.eth.contract.return_value = MagicMock()

        manager = SafeWalletManager(
            private_key=TEST_PRIVATE_KEY,
            rpc_url=TEST_RPC_URL,
        )

        v, r, s = manager._build_eip712_signature(
            payment_token="0x0000000000000000000000000000000000000000",
            payment=0,
            payment_receiver="0x0000000000000000000000000000000000000000",
        )

        # v should be 27 or 28
        assert v in (27, 28)
        # r and s should be 32-byte values
        assert isinstance(r, bytes) and len(r) == 32
        assert isinstance(s, bytes) and len(s) == 32

    def test_domain_separator(self, mock_web3):
        """Test get_domain_separator calls factory method."""
        mock_cls, mock_instance = mock_web3
        mock_contract = MagicMock()
        mock_instance.eth.contract.return_value = mock_contract

        expected_separator = bytes.fromhex("ab" * 32)
        mock_contract.functions.domainSeparator.return_value.call.return_value = expected_separator

        manager = SafeWalletManager(
            private_key=TEST_PRIVATE_KEY,
            rpc_url=TEST_RPC_URL,
        )

        result = manager.get_domain_separator()
        assert result == expected_separator
