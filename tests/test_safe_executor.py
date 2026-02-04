"""Tests for SafeExecutor class."""

from unittest.mock import MagicMock, patch

import pytest
from eth_account import Account

from lume_market_maker.safe.errors import (
    InsufficientBalanceError,
    SafeNotDeployedError,
)
from lume_market_maker.safe.executor import SafeExecutor
from lume_market_maker.safe.types import Operation, PositionBalances, SafeCall


# Test private key (DO NOT USE IN PRODUCTION)
TEST_PRIVATE_KEY = "0x" + "1" * 64
TEST_RPC_URL = "http://localhost:8545"
TEST_SAFE_ADDRESS = "0x1234567890123456789012345678901234567890"


@pytest.fixture
def test_account():
    """Create a test account."""
    return Account.from_key(TEST_PRIVATE_KEY)


@pytest.fixture
def mock_dependencies():
    """Mock all external dependencies."""
    with patch("lume_market_maker.safe.executor.Web3") as mock_web3, \
         patch("lume_market_maker.safe.executor.EthereumClient") as mock_eth_client, \
         patch("lume_market_maker.safe.executor.Safe") as mock_safe_cls:

        # Setup Web3 mock
        mock_w3_instance = MagicMock()
        mock_web3.HTTPProvider.return_value = MagicMock()
        mock_web3.return_value = mock_w3_instance
        mock_web3.to_checksum_address = lambda x: x

        # Safe is deployed (has code)
        mock_w3_instance.eth.get_code.return_value = b"\x60\x80"

        # Setup contract mock
        mock_contract = MagicMock()
        mock_w3_instance.eth.contract.return_value = mock_contract

        # Setup Safe mock
        mock_safe_instance = MagicMock()
        mock_safe_cls.return_value = mock_safe_instance

        yield {
            "web3_cls": mock_web3,
            "web3": mock_w3_instance,
            "eth_client": mock_eth_client,
            "safe_cls": mock_safe_cls,
            "safe": mock_safe_instance,
            "contract": mock_contract,
        }


class TestSafeExecutorInit:
    """Tests for SafeExecutor initialization."""

    def test_init_with_deployed_safe(self, mock_dependencies):
        """Test initialization succeeds when Safe is deployed."""
        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )
        assert executor.safe_address == TEST_SAFE_ADDRESS

    def test_init_with_undeployed_safe_raises(self, mock_dependencies):
        """Test initialization raises when Safe is not deployed."""
        mock_dependencies["web3"].eth.get_code.return_value = b""  # No code

        with pytest.raises(SafeNotDeployedError):
            SafeExecutor(
                private_key=TEST_PRIVATE_KEY,
                safe_address=TEST_SAFE_ADDRESS,
                rpc_url=TEST_RPC_URL,
            )

    def test_init_without_0x_prefix(self, mock_dependencies):
        """Test initialization with private key without 0x prefix."""
        executor = SafeExecutor(
            private_key="1" * 64,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )
        assert executor.account is not None

    def test_init_uses_config_defaults(self, mock_dependencies, monkeypatch):
        """Test initialization uses config defaults."""
        monkeypatch.setenv("LUME_ENV", "dev")

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        # Should use DEV_CONFIG defaults
        assert executor.ctf_address is not None
        assert executor.usdc_address is not None

    def test_init_with_custom_addresses(self, mock_dependencies):
        """Test initialization with custom addresses."""
        custom_ctf = "0xCTF0000000000000000000000000000000000000"
        custom_usdc = "0xUSDC000000000000000000000000000000000000"

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
            ctf_address=custom_ctf,
            usdc_address=custom_usdc,
        )

        assert executor.ctf_address == custom_ctf
        assert executor.usdc_address == custom_usdc


class TestQueryMethods:
    """Tests for query methods."""

    def test_get_safe_nonce(self, mock_dependencies):
        """Test get_safe_nonce returns nonce from Safe."""
        mock_dependencies["safe"].retrieve_nonce.return_value = 42

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        assert executor.get_safe_nonce() == 42

    def test_get_usdc_balance_default_address(self, mock_dependencies):
        """Test get_usdc_balance uses Safe address by default."""
        mock_dependencies["contract"].functions.balanceOf.return_value.call.return_value = 1000000

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        balance = executor.get_usdc_balance()
        assert balance == 1000000

    def test_get_usdc_balance_custom_address(self, mock_dependencies):
        """Test get_usdc_balance with custom address."""
        mock_dependencies["contract"].functions.balanceOf.return_value.call.return_value = 500000

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        custom_addr = "0xCustom0000000000000000000000000000000000"
        balance = executor.get_usdc_balance(custom_addr)
        assert balance == 500000

    def test_get_token_balances(self, mock_dependencies):
        """Test get_token_balances returns batch balances."""
        mock_dependencies["contract"].functions.balanceOfBatch.return_value.call.return_value = [
            100, 200, 300
        ]

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        balances = executor.get_token_balances(None, None, [1, 2, 3])
        assert balances == [100, 200, 300]

    def test_is_approved_for_all_true(self, mock_dependencies):
        """Test is_approved_for_all returns True when approved."""
        mock_dependencies["contract"].functions.isApprovedForAll.return_value.call.return_value = True

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        result = executor.is_approved_for_all(
            operator="0xOperator000000000000000000000000000000"
        )
        assert result is True

    def test_is_approved_for_all_false(self, mock_dependencies):
        """Test is_approved_for_all returns False when not approved."""
        mock_dependencies["contract"].functions.isApprovedForAll.return_value.call.return_value = False

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        result = executor.is_approved_for_all(
            operator="0xOperator000000000000000000000000000000"
        )
        assert result is False

    def test_is_approved_for_all_requires_operator(self, mock_dependencies):
        """Test is_approved_for_all raises when operator not provided."""
        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        with pytest.raises(ValueError, match="operator is required"):
            executor.is_approved_for_all()


class TestPositionBalances:
    """Tests for get_position_balances method."""

    def test_get_position_balances(self, mock_dependencies):
        """Test get_position_balances returns PositionBalances."""
        mock_contract = mock_dependencies["contract"]

        # Mock getCollectionId
        mock_contract.functions.getCollectionId.return_value.call.side_effect = [
            b"\x01" * 32,  # YES collection
            b"\x02" * 32,  # NO collection
        ]

        # Mock getPositionId
        mock_contract.functions.getPositionId.return_value.call.side_effect = [
            12345,  # YES token ID
            67890,  # NO token ID
        ]

        # Mock balanceOfBatch
        mock_contract.functions.balanceOfBatch.return_value.call.return_value = [
            1000000,  # YES balance
            500000,   # NO balance
        ]

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        balances = executor.get_position_balances(
            collateral_token="0xUSDC",
            condition_id="0x" + "ab" * 32,
        )

        assert isinstance(balances, PositionBalances)
        assert balances.yes_balance == 1000000
        assert balances.no_balance == 500000
        assert balances.yes_token_id == 12345
        assert balances.no_token_id == 67890


class TestApprovalMethods:
    """Tests for approval methods."""

    def test_approve_erc20(self, mock_dependencies):
        """Test approve_erc20 executes Safe transaction."""
        mock_safe_tx = MagicMock()
        mock_dependencies["safe"].build_multisig_tx.return_value = mock_safe_tx
        mock_safe_tx.execute.return_value = (bytes.fromhex("abcd" * 16), None)

        mock_dependencies["contract"].encode_abi.return_value = "0x1234"

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        tx_hash = executor.approve_erc20(
            token_address="0xToken",
            spender="0xSpender",
            amount=2**256 - 1,
        )

        assert tx_hash is not None
        mock_dependencies["safe"].build_multisig_tx.assert_called_once()

    def test_approve_erc1155(self, mock_dependencies):
        """Test approve_erc1155 executes Safe transaction."""
        mock_safe_tx = MagicMock()
        mock_dependencies["safe"].build_multisig_tx.return_value = mock_safe_tx
        mock_safe_tx.execute.return_value = (bytes.fromhex("abcd" * 16), None)

        mock_dependencies["contract"].encode_abi.return_value = "0x1234"

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        tx_hash = executor.approve_erc1155(
            ctf_address=None,
            operator="0xOperator",
            approved=True,
        )

        assert tx_hash is not None


class TestPositionManagement:
    """Tests for position management methods."""

    def test_split_position(self, mock_dependencies):
        """Test split_position executes Safe transaction."""
        mock_safe_tx = MagicMock()
        mock_dependencies["safe"].build_multisig_tx.return_value = mock_safe_tx
        mock_safe_tx.execute.return_value = (bytes.fromhex("1234" * 16), None)

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        tx_hash = executor.split_position(
            collateral_token="0xUSDC",
            condition_id="0x" + "ab" * 32,
            amount=1000000,
        )

        assert tx_hash is not None

    def test_split_position_custom_partition(self, mock_dependencies):
        """Test split_position with custom partition."""
        mock_safe_tx = MagicMock()
        mock_dependencies["safe"].build_multisig_tx.return_value = mock_safe_tx
        mock_safe_tx.execute.return_value = (bytes.fromhex("1234" * 16), None)

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        tx_hash = executor.split_position(
            collateral_token="0xUSDC",
            condition_id="0x" + "ab" * 32,
            amount=1000000,
            partition=[1, 2, 4],  # Custom partition
        )

        assert tx_hash is not None

    def test_merge_positions(self, mock_dependencies):
        """Test merge_positions executes Safe transaction."""
        mock_safe_tx = MagicMock()
        mock_dependencies["safe"].build_multisig_tx.return_value = mock_safe_tx
        mock_safe_tx.execute.return_value = (bytes.fromhex("5678" * 16), None)

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        tx_hash = executor.merge_positions(
            collateral_token="0xUSDC",
            condition_id="0x" + "cd" * 32,
            amount=500000,
        )

        assert tx_hash is not None

    def test_redeem_positions(self, mock_dependencies):
        """Test redeem_positions executes Safe transaction."""
        mock_safe_tx = MagicMock()
        mock_dependencies["safe"].build_multisig_tx.return_value = mock_safe_tx
        mock_safe_tx.execute.return_value = (bytes.fromhex("9abc" * 16), None)

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        tx_hash = executor.redeem_positions(
            collateral_token="0xUSDC",
            condition_id="0x" + "ef" * 32,
        )

        assert tx_hash is not None


class TestFundManagement:
    """Tests for fund management methods."""

    def test_withdraw_funds_success(self, mock_dependencies):
        """Test withdraw_funds executes Safe transaction."""
        # Safe has sufficient balance
        mock_dependencies["contract"].functions.balanceOf.return_value.call.return_value = 1000000

        mock_safe_tx = MagicMock()
        mock_dependencies["safe"].build_multisig_tx.return_value = mock_safe_tx
        mock_safe_tx.execute.return_value = (bytes.fromhex("def0" * 16), None)

        mock_dependencies["contract"].encode_abi.return_value = "0x1234"

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        tx_hash = executor.withdraw_funds(
            token_address="0xToken",
            to_address="0xRecipient",
            amount=500000,
        )

        assert tx_hash is not None

    def test_withdraw_funds_insufficient_balance(self, mock_dependencies):
        """Test withdraw_funds raises on insufficient balance."""
        # Safe has insufficient balance
        mock_dependencies["contract"].functions.balanceOf.return_value.call.return_value = 100000

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        with pytest.raises(InsufficientBalanceError) as exc_info:
            executor.withdraw_funds(
                token_address="0xToken",
                to_address="0xRecipient",
                amount=500000,
            )

        assert exc_info.value.required == 500000
        assert exc_info.value.available == 100000


class TestBatchExecution:
    """Tests for batch execution methods."""

    def test_execute_multisend(self, mock_dependencies):
        """Test execute_multisend executes batched calls."""
        mock_safe_tx = MagicMock()
        mock_dependencies["safe"].build_multisig_tx.return_value = mock_safe_tx
        mock_safe_tx.execute.return_value = (bytes.fromhex("batch" + "0" * 27), None)

        mock_dependencies["contract"].encode_abi.return_value = "0x1234"

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        calls = [
            SafeCall(
                target="0x1111111111111111111111111111111111111111",
                value=0,
                data=b"\x01\x02\x03",
            ),
            SafeCall(
                target="0x2222222222222222222222222222222222222222",
                value=100,
                data=b"\x04\x05\x06",
            ),
        ]

        tx_hash = executor.execute_multisend(calls)

        assert tx_hash is not None
        # Should be called with DELEGATECALL operation
        call_args = mock_dependencies["safe"].build_multisig_tx.call_args
        assert call_args.kwargs.get("operation") == int(Operation.DELEGATECALL)

    def test_execute_multisend_empty_calls(self, mock_dependencies):
        """Test execute_multisend with empty call list."""
        mock_safe_tx = MagicMock()
        mock_dependencies["safe"].build_multisig_tx.return_value = mock_safe_tx
        mock_safe_tx.execute.return_value = (bytes.fromhex("empty" + "0" * 27), None)

        mock_dependencies["contract"].encode_abi.return_value = "0x1234"

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        tx_hash = executor.execute_multisend([])
        assert tx_hash is not None


class TestInternalMethods:
    """Tests for internal helper methods."""

    def test_to_bytes32_with_0x_prefix(self, mock_dependencies):
        """Test _to_bytes32 with 0x prefix."""
        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        result = executor._to_bytes32("0x" + "ab" * 32)
        assert len(result) == 32
        assert result == bytes.fromhex("ab" * 32)

    def test_to_bytes32_without_0x_prefix(self, mock_dependencies):
        """Test _to_bytes32 without 0x prefix."""
        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        result = executor._to_bytes32("cd" * 32)
        assert len(result) == 32
        assert result == bytes.fromhex("cd" * 32)

    def test_to_bytes32_short_input_pads(self, mock_dependencies):
        """Test _to_bytes32 pads short input."""
        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        result = executor._to_bytes32("0x1234")
        assert len(result) == 32
        # Should be left-padded with zeros
        assert result.hex().endswith("1234")


class TestNegRiskAdapter:
    """Tests for NegRisk adapter methods."""

    def test_execute_merge_neg_risk(self, mock_dependencies):
        """Test execute_merge_neg_risk executes transaction."""
        mock_safe_tx = MagicMock()
        mock_dependencies["safe"].build_multisig_tx.return_value = mock_safe_tx
        mock_safe_tx.execute.return_value = (bytes.fromhex("neg0" * 16), None)

        mock_dependencies["contract"].encode_abi.return_value = "0x1234"

        executor = SafeExecutor(
            private_key=TEST_PRIVATE_KEY,
            safe_address=TEST_SAFE_ADDRESS,
            rpc_url=TEST_RPC_URL,
        )

        tx_hash = executor.execute_merge_neg_risk(
            adapter_address="0xAdapter",
            condition_id="0x" + "ff" * 32,
            amount=1000000,
        )

        assert tx_hash is not None
