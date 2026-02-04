"""Safe wallet creation and management for Lume."""

from __future__ import annotations

import json
from pathlib import Path

from eth_account import Account
from eth_account.signers.local import LocalAccount
from web3 import Web3

from lume_market_maker.constants import (
    SAFE_PROXY_FACTORY,
    ZERO_ADDRESS,
    get_config_with_env_overrides,
)

from .errors import SafeNotDeployedError, SafeWalletError


def _load_abi(filename: str) -> list:
    """Load ABI from the abis folder."""
    abis_dir = Path(__file__).parent.parent.parent / "abis"
    with open(abis_dir / filename) as f:
        return json.load(f)


SAFE_PROXY_FACTORY_ABI = _load_abi("safe_proxy_factory_abi.json")
SAFE_ABI = _load_abi("safe_abi.json")


class SafeWalletManager:
    """Manage Safe wallet creation and deployment via Lume SafeProxyFactory."""

    # EIP-712 constants for Lume SafeProxyFactory
    DOMAIN_NAME = "Lume Contract Proxy Factory"
    CREATE_PROXY_TYPEHASH = "CreateProxy(address paymentToken,uint256 payment,address paymentReceiver)"

    def __init__(
        self,
        private_key: str,
        rpc_url: str,
        factory_address: str | None = None,
        chain_id: int | None = None,
    ):
        """
        Initialize the SafeWalletManager.

        Args:
            private_key: Private key of the owner
            rpc_url: RPC URL for the blockchain
            factory_address: Safe Proxy Factory address (optional, uses config default)
            chain_id: Chain ID (optional, uses config default)
        """
        if not private_key.startswith("0x"):
            private_key = f"0x{private_key}"

        self.w3 = Web3(Web3.HTTPProvider(rpc_url))
        self.account: LocalAccount = Account.from_key(private_key)

        config = get_config_with_env_overrides()
        self.factory_address = Web3.to_checksum_address(
            factory_address or config.safe_proxy_factory
        )
        self.chain_id = chain_id or config.chain_id

        self.factory = self.w3.eth.contract(
            address=self.factory_address, abi=SAFE_PROXY_FACTORY_ABI
        )

    def compute_safe_address(self, owner: str | None = None) -> str:
        """
        Compute the deterministic Safe address for an owner.

        Args:
            owner: Owner address (defaults to account address)

        Returns:
            Predicted Safe proxy address
        """
        owner = Web3.to_checksum_address(owner or self.account.address)
        return self.factory.functions.computeProxyAddress(owner).call()

    def is_safe_deployed(self, safe_address: str | None = None) -> bool:
        """
        Check if a Safe is deployed at the given address.

        Args:
            safe_address: Safe address to check (defaults to computed address)

        Returns:
            True if Safe is deployed, False otherwise
        """
        if safe_address is None:
            safe_address = self.compute_safe_address()

        safe_address = Web3.to_checksum_address(safe_address)
        code = self.w3.eth.get_code(safe_address)
        return len(code) > 0

    def _build_eip712_signature(
        self,
        payment_token: str,
        payment: int,
        payment_receiver: str,
    ) -> tuple[int, bytes, bytes]:
        """
        Build EIP-712 signature for createProxy.

        Args:
            payment_token: Token for payment (0x0 for ETH)
            payment: Amount to pay
            payment_receiver: Receiver of payment

        Returns:
            Tuple of (v, r, s) signature components
        """
        # Build EIP-712 typed data
        typed_data = {
            "types": {
                "EIP712Domain": [
                    {"name": "name", "type": "string"},
                    {"name": "chainId", "type": "uint256"},
                    {"name": "verifyingContract", "type": "address"},
                ],
                "CreateProxy": [
                    {"name": "paymentToken", "type": "address"},
                    {"name": "payment", "type": "uint256"},
                    {"name": "paymentReceiver", "type": "address"},
                ],
            },
            "primaryType": "CreateProxy",
            "domain": {
                "name": self.DOMAIN_NAME,
                "chainId": self.chain_id,
                "verifyingContract": self.factory_address,
            },
            "message": {
                "paymentToken": Web3.to_checksum_address(payment_token),
                "payment": payment,
                "paymentReceiver": Web3.to_checksum_address(payment_receiver),
            },
        }

        # Sign the typed data
        signed = self.account.sign_typed_data(full_message=typed_data)

        # Extract v, r, s
        v = signed.v
        r = signed.r.to_bytes(32, "big")
        s = signed.s.to_bytes(32, "big")

        return v, r, s

    def create_safe_wallet(
        self,
        payment_token: str = ZERO_ADDRESS,
        payment: int = 0,
        payment_receiver: str = ZERO_ADDRESS,
    ) -> str:
        """
        Deploy a new Safe wallet proxy via Lume SafeProxyFactory.

        The Safe is created with the signer of the EIP-712 message as the owner.

        Args:
            payment_token: Token for payment (0x0 for ETH/native token)
            payment: Amount to pay for deployment
            payment_receiver: Receiver of payment

        Returns:
            Deployed Safe proxy address

        Raises:
            SafeWalletError: If deployment fails
        """
        predicted_address = self.compute_safe_address()

        # Check if already deployed
        if self.is_safe_deployed(predicted_address):
            return predicted_address

        # Build signature
        v, r, s = self._build_eip712_signature(
            payment_token, payment, payment_receiver
        )

        # Build and send transaction
        tx = self.factory.functions.createProxy(
            Web3.to_checksum_address(payment_token),
            payment,
            Web3.to_checksum_address(payment_receiver),
            (v, r, s),  # Sig struct
        ).build_transaction(
            {
                "from": self.account.address,
                "nonce": self.w3.eth.get_transaction_count(self.account.address),
                "gas": 500000,
                "gasPrice": self.w3.eth.gas_price,
                "chainId": self.chain_id,
            }
        )

        signed_tx = self.account.sign_transaction(tx)
        tx_hash = self.w3.eth.send_raw_transaction(signed_tx.raw_transaction)
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)

        if receipt["status"] != 1:
            raise SafeWalletError(f"Safe deployment failed: {tx_hash.hex()}")

        # Verify deployment
        if not self.is_safe_deployed(predicted_address):
            raise SafeWalletError(
                f"Safe not found at predicted address: {predicted_address}"
            )

        return predicted_address

    def get_safe_info(self, safe_address: str | None = None) -> dict:
        """
        Get information about a deployed Safe.

        Args:
            safe_address: Safe address (defaults to computed address)

        Returns:
            Dict with owners, threshold, and nonce

        Raises:
            SafeNotDeployedError: If Safe is not deployed
        """
        if safe_address is None:
            safe_address = self.compute_safe_address()

        safe_address = Web3.to_checksum_address(safe_address)

        if not self.is_safe_deployed(safe_address):
            raise SafeNotDeployedError(safe_address)

        safe = self.w3.eth.contract(address=safe_address, abi=SAFE_ABI)

        return {
            "address": safe_address,
            "owners": safe.functions.getOwners().call(),
            "threshold": safe.functions.getThreshold().call(),
            "nonce": safe.functions.nonce().call(),
        }

    def get_domain_separator(self) -> bytes:
        """Get the EIP-712 domain separator from the factory contract."""
        return self.factory.functions.domainSeparator().call()

    def get_factory_info(self) -> dict:
        """
        Get information about the SafeProxyFactory.

        Returns:
            Dict with masterCopy, fallbackHandler, and domainSeparator
        """
        return {
            "address": self.factory_address,
            "masterCopy": self.factory.functions.masterCopy().call(),
            "fallbackHandler": self.factory.functions.fallbackHandler().call(),
            "domainSeparator": self.factory.functions.domainSeparator().call().hex(),
        }
