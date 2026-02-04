"""Safe transaction executor for position management."""

from __future__ import annotations

import json
from pathlib import Path

from eth_account import Account
from eth_account.signers.local import LocalAccount
from safe_eth.eth import EthereumClient
from safe_eth.safe import Safe
from web3 import Web3

from lume_market_maker.constants import (
    CTF_ADDRESS,
    SAFE_MULTISEND,
    USDC_ADDRESS,
    get_config_with_env_overrides,
)

from .errors import (
    InsufficientBalanceError,
    SafeExecutionError,
    SafeNotDeployedError,
)
from .types import Operation, PositionBalances, SafeCall


def _load_abi(filename: str) -> list:
    """Load ABI from the abis folder."""
    abis_dir = Path(__file__).parent.parent.parent / "abis"
    with open(abis_dir / filename) as f:
        return json.load(f)


CTF_ABI = _load_abi("ctf_abi.json")
NEG_RISK_ADAPTER_ABI = _load_abi("neg_risk_adapter_abi.json")
ERC20_ABI = _load_abi("erc20_abi.json")
MULTISEND_ABI = _load_abi("multisend_abi.json")


class SafeExecutor:
    """Execute transactions via Gnosis Safe."""

    def __init__(
        self,
        private_key: str,
        safe_address: str,
        rpc_url: str,
        ctf_address: str | None = None,
        usdc_address: str | None = None,
        multisend_address: str | None = None,
    ):
        """
        Initialize the SafeExecutor.

        Args:
            private_key: Private key of an owner of the Safe
            safe_address: Address of the Gnosis Safe
            rpc_url: RPC URL for the blockchain
            ctf_address: CTF contract address (optional, uses config default)
            usdc_address: USDC token address (optional, uses config default)
            multisend_address: MultiSend contract address (optional, uses config default)
        """
        if not private_key.startswith("0x"):
            private_key = f"0x{private_key}"

        self.w3 = Web3(Web3.HTTPProvider(rpc_url))
        self.ethereum_client = EthereumClient(rpc_url)
        self.account: LocalAccount = Account.from_key(private_key)
        self.safe_address = Web3.to_checksum_address(safe_address)

        # Verify Safe is deployed
        if self.w3.eth.get_code(self.safe_address) == b"":
            raise SafeNotDeployedError(safe_address)

        self.safe = Safe(self.safe_address, self.ethereum_client)

        config = get_config_with_env_overrides()
        self.ctf_address = Web3.to_checksum_address(ctf_address or config.ctf_address)
        self.usdc_address = Web3.to_checksum_address(
            usdc_address or config.usdc_address
        )
        self.multisend_address = Web3.to_checksum_address(
            multisend_address or config.safe_multisend
        )

        # Contract instances
        self.ctf = self.w3.eth.contract(address=self.ctf_address, abi=CTF_ABI)
        self.usdc = self.w3.eth.contract(address=self.usdc_address, abi=ERC20_ABI)
        self.multisend = self.w3.eth.contract(
            address=self.multisend_address, abi=MULTISEND_ABI
        )

    # ========== Query Methods ==========

    def get_safe_nonce(self) -> int:
        """Get the current nonce of the Safe."""
        return self.safe.retrieve_nonce()

    def get_usdc_balance(self, address: str | None = None) -> int:
        """
        Get USDC balance for an address.

        Args:
            address: Address to check (defaults to Safe address)

        Returns:
            USDC balance in atomic units
        """
        address = Web3.to_checksum_address(address or self.safe_address)
        return self.usdc.functions.balanceOf(address).call()

    def get_usdc_allowance(self, owner: str | None = None, spender: str | None = None) -> int:
        """
        Get USDC allowance.

        Args:
            owner: Token owner (defaults to Safe address)
            spender: Approved spender (defaults to CTF address)

        Returns:
            Allowance in atomic units
        """
        owner = Web3.to_checksum_address(owner or self.safe_address)
        spender = Web3.to_checksum_address(spender or self.ctf_address)
        return self.usdc.functions.allowance(owner, spender).call()

    def get_token_balances(
        self, ctf_address: str | None, owner: str | None, token_ids: list[int]
    ) -> list[int]:
        """
        Query balanceOfBatch for multiple token IDs.

        Args:
            ctf_address: Address of the CTF contract (optional, uses default)
            owner: Address to check balances for (optional, uses Safe address)
            token_ids: List of ERC-1155 token IDs

        Returns:
            List of balances corresponding to each token ID
        """
        ctf_address = Web3.to_checksum_address(ctf_address or self.ctf_address)
        owner = Web3.to_checksum_address(owner or self.safe_address)

        ctf = self.w3.eth.contract(address=ctf_address, abi=CTF_ABI)
        owners = [owner] * len(token_ids)
        return ctf.functions.balanceOfBatch(owners, token_ids).call()

    def get_position_balances(
        self,
        collateral_token: str,
        condition_id: str,
        owner: str | None = None,
    ) -> PositionBalances:
        """
        Get YES and NO token balances for a condition.

        Args:
            collateral_token: Collateral token address
            condition_id: Condition ID (hex string)
            owner: Owner address (defaults to Safe address)

        Returns:
            PositionBalances with YES/NO balances and token IDs
        """
        owner = Web3.to_checksum_address(owner or self.safe_address)
        collateral_token = Web3.to_checksum_address(collateral_token)
        condition_id_bytes = self._to_bytes32(condition_id)

        # Get collection IDs for YES (index 1) and NO (index 2)
        yes_collection_id = self.ctf.functions.getCollectionId(
            bytes(32), condition_id_bytes, 1
        ).call()
        no_collection_id = self.ctf.functions.getCollectionId(
            bytes(32), condition_id_bytes, 2
        ).call()

        # Get position IDs (token IDs)
        yes_token_id = self.ctf.functions.getPositionId(
            collateral_token, yes_collection_id
        ).call()
        no_token_id = self.ctf.functions.getPositionId(
            collateral_token, no_collection_id
        ).call()

        # Get balances
        balances = self.get_token_balances(
            self.ctf_address, owner, [yes_token_id, no_token_id]
        )

        return PositionBalances(
            yes_balance=balances[0],
            no_balance=balances[1],
            yes_token_id=yes_token_id,
            no_token_id=no_token_id,
        )

    def is_approved_for_all(
        self, operator: str, owner: str | None = None
    ) -> bool:
        """
        Check if operator is approved for all ERC-1155 tokens.

        Args:
            operator: Approved operator (required)
            owner: Token owner (defaults to Safe address)

        Returns:
            True if approved, False otherwise
        """
        owner = Web3.to_checksum_address(owner or self.safe_address)
        operator = Web3.to_checksum_address(operator)
        return self.ctf.functions.isApprovedForAll(owner, operator).call()

    # ========== Approval Functions ==========

    def approve_erc20(
        self,
        token_address: str,
        spender: str,
        amount: int = 2**256 - 1,
    ) -> str:
        """
        Approve ERC-20 token spending via Safe.

        Args:
            token_address: Token contract address
            spender: Address to approve
            amount: Amount to approve (defaults to max uint256)

        Returns:
            Transaction hash
        """
        token = self.w3.eth.contract(
            address=Web3.to_checksum_address(token_address), abi=ERC20_ABI
        )
        calldata = token.encode_abi(
            abi_element_identifier="approve",
            args=[Web3.to_checksum_address(spender), amount],
        )
        return self._exec_safe_tx(token_address, calldata)

    def approve_erc1155(
        self,
        ctf_address: str | None,
        operator: str,
        approved: bool = True,
    ) -> str:
        """
        Set approval for all ERC-1155 tokens via Safe.

        Args:
            ctf_address: CTF contract address (optional, uses default)
            operator: Address to approve
            approved: Whether to approve or revoke

        Returns:
            Transaction hash
        """
        ctf_address = Web3.to_checksum_address(ctf_address or self.ctf_address)
        ctf = self.w3.eth.contract(address=ctf_address, abi=CTF_ABI)
        calldata = ctf.encode_abi(
            abi_element_identifier="setApprovalForAll",
            args=[Web3.to_checksum_address(operator), approved],
        )
        return self._exec_safe_tx(ctf_address, calldata)

    # ========== Position Management ==========

    def split_position(
        self,
        collateral_token: str,
        condition_id: str,
        amount: int,
        partition: list[int] | None = None,
    ) -> str:
        """
        Split collateral into conditional tokens via Safe.

        Args:
            collateral_token: Collateral token address
            condition_id: Condition ID (hex string)
            amount: Amount to split (in atomic units)
            partition: Index sets (defaults to [1, 2] for binary)

        Returns:
            Transaction hash
        """
        if partition is None:
            partition = [1, 2]

        condition_id_bytes = self._to_bytes32(condition_id)

        calldata = self.ctf.encode_abi(
            abi_element_identifier="splitPosition",
            args=[
                Web3.to_checksum_address(collateral_token),
                bytes(32),  # parentCollectionId = 0
                condition_id_bytes,
                partition,
                amount,
            ],
        )
        return self._exec_safe_tx(self.ctf_address, calldata)

    def merge_positions(
        self,
        collateral_token: str,
        condition_id: str,
        amount: int,
        partition: list[int] | None = None,
    ) -> str:
        """
        Merge conditional tokens back into collateral via Safe.

        Args:
            collateral_token: Collateral token address
            condition_id: Condition ID (hex string)
            amount: Amount to merge (in atomic units)
            partition: Index sets (defaults to [1, 2] for binary)

        Returns:
            Transaction hash
        """
        if partition is None:
            partition = [1, 2]

        condition_id_bytes = self._to_bytes32(condition_id)

        calldata = self.ctf.encode_abi(
            abi_element_identifier="mergePositions",
            args=[
                Web3.to_checksum_address(collateral_token),
                bytes(32),  # parentCollectionId = 0
                condition_id_bytes,
                partition,
                amount,
            ],
        )
        return self._exec_safe_tx(self.ctf_address, calldata)

    def redeem_positions(
        self,
        collateral_token: str,
        condition_id: str,
        index_sets: list[int] | None = None,
    ) -> str:
        """
        Redeem winning positions after market resolution via Safe.

        Args:
            collateral_token: Collateral token address
            condition_id: Condition ID (hex string)
            index_sets: Index sets to redeem (defaults to [1, 2])

        Returns:
            Transaction hash
        """
        if index_sets is None:
            index_sets = [1, 2]

        condition_id_bytes = self._to_bytes32(condition_id)

        calldata = self.ctf.encode_abi(
            abi_element_identifier="redeemPositions",
            args=[
                Web3.to_checksum_address(collateral_token),
                bytes(32),  # parentCollectionId = 0
                condition_id_bytes,
                index_sets,
            ],
        )
        return self._exec_safe_tx(self.ctf_address, calldata)

    # ========== Fund Management ==========

    def deposit_funds(self, token_address: str, amount: int) -> str:
        """
        Deposit ERC-20 tokens from EOA to Safe.

        This is executed from the EOA directly, not via Safe.
        If the EOA's allowance for the Safe is insufficient, an approve
        transaction (max uint256) will be automatically submitted first.

        Args:
            token_address: Token contract address
            amount: Amount to deposit (in atomic units)

        Returns:
            Transaction hash

        Raises:
            InsufficientBalanceError: If EOA has insufficient balance
            SafeExecutionError: If deposit transaction fails
        """
        token_address = Web3.to_checksum_address(token_address)
        token = self.w3.eth.contract(address=token_address, abi=ERC20_ABI)

        # Check EOA balance
        eoa_balance = token.functions.balanceOf(self.account.address).call()
        if eoa_balance < amount:
            raise InsufficientBalanceError(token_address, amount, eoa_balance)

        # Check allowance
        allowance = token.functions.allowance(
            self.account.address, self.safe_address
        ).call()
        if allowance < amount:
            # Approve first
            approve_tx = token.functions.approve(
                self.safe_address, 2**256 - 1
            ).build_transaction(
                {
                    "from": self.account.address,
                    "nonce": self.w3.eth.get_transaction_count(self.account.address),
                    "gas": 100000,
                    "gasPrice": self.w3.eth.gas_price,
                }
            )
            signed_approve = self.account.sign_transaction(approve_tx)
            approve_hash = self.w3.eth.send_raw_transaction(
                signed_approve.raw_transaction
            )
            self.w3.eth.wait_for_transaction_receipt(approve_hash)

        # Transfer to Safe
        transfer_tx = token.functions.transfer(
            self.safe_address, amount
        ).build_transaction(
            {
                "from": self.account.address,
                "nonce": self.w3.eth.get_transaction_count(self.account.address),
                "gas": 100000,
                "gasPrice": self.w3.eth.gas_price,
            }
        )
        signed_transfer = self.account.sign_transaction(transfer_tx)
        tx_hash = self.w3.eth.send_raw_transaction(signed_transfer.raw_transaction)
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)

        if receipt["status"] != 1:
            raise SafeExecutionError(f"Deposit failed: {tx_hash.hex()}")

        return tx_hash.hex()

    def withdraw_funds(
        self,
        token_address: str,
        to_address: str,
        amount: int,
    ) -> str:
        """
        Withdraw ERC-20 tokens from Safe to an address.

        Args:
            token_address: Token contract address
            to_address: Recipient address
            amount: Amount to withdraw (in atomic units)

        Returns:
            Transaction hash

        Raises:
            InsufficientBalanceError: If Safe has insufficient balance
        """
        token_address = Web3.to_checksum_address(token_address)
        token = self.w3.eth.contract(address=token_address, abi=ERC20_ABI)

        # Check Safe balance
        safe_balance = token.functions.balanceOf(self.safe_address).call()
        if safe_balance < amount:
            raise InsufficientBalanceError(token_address, amount, safe_balance)

        calldata = token.encode_abi(
            abi_element_identifier="transfer",
            args=[Web3.to_checksum_address(to_address), amount],
        )
        return self._exec_safe_tx(token_address, calldata)

    # ========== Batch Execution ==========

    def execute_multisend(self, calls: list[SafeCall]) -> str:
        """
        Execute multiple calls in a single Safe transaction via MultiSend.

        Args:
            calls: List of SafeCall objects to execute (must not be empty)

        Returns:
            Transaction hash

        Raises:
            ValueError: If calls list is empty
        """
        if not calls:
            raise ValueError("calls list must not be empty")

        # Encode transactions for MultiSend
        # Format: operation (1 byte) + to (20 bytes) + value (32 bytes) + data length (32 bytes) + data
        packed = b""
        for call in calls:
            target = bytes.fromhex(call.target[2:])
            value = call.value.to_bytes(32, "big")
            data_len = len(call.data).to_bytes(32, "big")
            packed += bytes([call.operation]) + target + value + data_len + call.data

        calldata = self.multisend.encode_abi(
            abi_element_identifier="multiSend",
            args=[packed],
        )

        # Execute via Safe with DELEGATECALL to MultiSend
        return self._exec_safe_tx(
            self.multisend_address, calldata, operation=Operation.DELEGATECALL
        )

    # ========== NegRisk Adapter ==========

    def execute_merge_neg_risk(
        self,
        adapter_address: str,
        condition_id: str,
        amount: int,
    ) -> str:
        """
        Execute NegRisk mergePositions via Safe.

        Args:
            adapter_address: NegRisk adapter address
            condition_id: Condition ID (hex string)
            amount: Amount to merge

        Returns:
            Transaction hash
        """
        adapter = self.w3.eth.contract(
            address=Web3.to_checksum_address(adapter_address), abi=NEG_RISK_ADAPTER_ABI
        )
        condition_id_bytes = self._to_bytes32(condition_id)

        calldata = adapter.encode_abi(
            abi_element_identifier="mergePositions",
            args=[condition_id_bytes, amount],
        )
        return self._exec_safe_tx(adapter_address, calldata)

    # ========== Internal Methods ==========

    def _to_bytes32(self, hex_string: str) -> bytes:
        """Convert hex string to bytes32."""
        if hex_string.startswith("0x"):
            hex_string = hex_string[2:]
        return bytes.fromhex(hex_string.zfill(64))

    def _exec_safe_tx(
        self,
        to: str,
        data: str,
        value: int = 0,
        operation: Operation = Operation.CALL,
    ) -> str:
        """
        Build, sign, and execute a Safe transaction.

        Args:
            to: Target contract address
            data: Encoded calldata
            value: ETH value to send
            operation: Call operation type

        Returns:
            Transaction hash

        Raises:
            SafeExecutionError: If transaction fails
        """
        to_address = Web3.to_checksum_address(to)

        # Convert data to bytes
        if isinstance(data, str):
            data_bytes = (
                bytes.fromhex(data[2:]) if data.startswith("0x") else bytes.fromhex(data)
            )
        else:
            data_bytes = data

        # Build the Safe transaction
        safe_tx = self.safe.build_multisig_tx(
            to=to_address,
            value=value,
            data=data_bytes,
            operation=int(operation),
        )

        # Sign the transaction
        safe_tx.sign(self.account.key)

        # Execute the transaction
        tx_hash, _ = safe_tx.execute(self.account.key)

        return tx_hash.hex() if hasattr(tx_hash, "hex") else str(tx_hash)
