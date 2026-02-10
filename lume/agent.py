"""Agent registration and authentication for Lume.

This module provides functionality for autonomous trading agents to register
and authenticate with the Lume platform without requiring Privy or frontend
authentication.

The agent registration flow uses EIP-712 wallet signatures:
1. Agent requests a challenge nonce
2. Agent signs the challenge with its wallet private key
3. Backend validates signature and creates/returns user record

Example:
    from lume.agent import AgentClient

    # Initialize agent with private key
    agent = AgentClient(
        private_key="0x...",
        agent_id="my-trading-bot",
        display_name="My Trading Bot",
    )

    # Register/authenticate (creates user if backend supports auto-registration)
    info = agent.register()
    print(f"Registered as: {info.user_id}")

    # Now use all standard LumeClient methods
    markets = agent.get_all_markets()
"""

from __future__ import annotations

import getpass
from dataclasses import dataclass
from typing import Any, Optional

from eth_account import Account

from lume.client import LumeClient
from lume.constants import SIGNATURE_TYPE_POLY_GNOSIS_SAFE, get_config_with_env_overrides
from lume.exceptions import GraphQLError
from lume.utils import (
    DEFAULT_KEYSTORE_PATH,
    decrypt_private_key,
    encrypt_private_key,
    generate_wallet,
    keystore_exists,
    load_keystore,
    save_keystore,
)


class AgentRegistrationError(GraphQLError):
    """Error during agent registration.

    This typically occurs when:
    - The wallet signature is invalid
    - The backend does not support auto-registration and the user doesn't exist
    - Network or API errors during registration
    """

    def __init__(self, message: str, wallet_address: Optional[str] = None):
        self.wallet_address = wallet_address
        super().__init__(message)


@dataclass
class AgentInfo:
    """Information about a registered agent.

    Attributes:
        user_id: The user ID in the Lume system (typically the wallet address)
        wallet_address: The agent's EOA wallet address
        proxy_wallet_address: The agent's proxy wallet for trading
        username: Optional username set for the agent
        is_registered: Whether the agent is successfully registered
        agent_id: Optional agent identifier for tracking
        display_name: Optional display name for the agent
    """

    user_id: str
    wallet_address: str
    proxy_wallet_address: Optional[str] = None
    username: Optional[str] = None
    is_registered: bool = False
    agent_id: Optional[str] = None
    display_name: Optional[str] = None

    def __repr__(self) -> str:
        status = "registered" if self.is_registered else "not registered"
        name = self.display_name or self.agent_id or self.wallet_address[:10] + "..."
        return f"AgentInfo({name}, {status})"


class AgentClient(LumeClient):
    """Client for autonomous trading agents.

    Extends LumeClient with agent-specific registration and authentication
    functionality. Uses EIP-712 wallet signatures for authentication,
    which doesn't require Privy or frontend integration.

    The authentication flow:
    1. Initialize with private key and optional agent metadata
    2. Call register() to authenticate and create user record
    3. Use all standard LumeClient methods for trading

    Args:
        private_key: Private key for signing (hex string with or without 0x prefix)
        agent_id: Optional identifier for this agent (e.g., "my-trading-bot")
        display_name: Optional human-readable name (e.g., "My Trading Bot v1.0")
        api_url: GraphQL API endpoint URL (default: from env config)
        chain_id: Chain ID for the network (default: from env config)
        fee_rate_bps: Fee rate in basis points
        proxy_wallet: Optional proxy wallet address
        signature_type: Signature type (default: POLY_GNOSIS_SAFE)
        ctf_exchange_address: Optional override for CTF exchange
        negrisk_exchange_address: Optional override for NegRisk exchange
        auto_register: Whether to automatically register on init (default: False)

    Example:
        # Basic usage
        agent = AgentClient(private_key="0x...")
        info = agent.register()

        # With agent metadata
        agent = AgentClient(
            private_key="0x...",
            agent_id="momentum-trader-001",
            display_name="Momentum Trading Bot",
        )
        info = agent.register()
        print(f"Agent {info.display_name} registered with ID {info.user_id}")

        # Trading operations (same as LumeClient)
        agent.create_and_place_order(order_args)
    """

    def __init__(
        self,
        private_key: str,
        agent_id: Optional[str] = None,
        display_name: Optional[str] = None,
        api_url: Optional[str] = None,
        chain_id: Optional[int] = None,
        fee_rate_bps: Optional[int] = None,
        proxy_wallet: Optional[str] = None,
        signature_type: int = SIGNATURE_TYPE_POLY_GNOSIS_SAFE,
        ctf_exchange_address: Optional[str] = None,
        negrisk_exchange_address: Optional[str] = None,
        auto_register: bool = False,
    ):
        """Initialize agent client."""
        self._agent_id = agent_id
        self._display_name = display_name
        self._agent_info: Optional[AgentInfo] = None
        self._is_registered = False

        # Initialize parent LumeClient
        # Note: This will attempt to fetch proxy wallet, which requires the user to exist.
        # If user doesn't exist and auto-registration is enabled on backend, it will be created.
        try:
            super().__init__(
                private_key=private_key,
                api_url=api_url,
                chain_id=chain_id,
                fee_rate_bps=fee_rate_bps,
                proxy_wallet=proxy_wallet,
                signature_type=signature_type,
                ctf_exchange_address=ctf_exchange_address,
                negrisk_exchange_address=negrisk_exchange_address,
            )
        except GraphQLError as e:
            # If user doesn't exist, we might get an error here
            # Re-raise with more context for agents
            if "not found" in str(e).lower() or "unauthorized" in str(e).lower():
                raise AgentRegistrationError(
                    f"Agent authentication failed. The backend may not support "
                    f"auto-registration. Error: {e}",
                    wallet_address=None,  # We don't have eoa_address yet
                ) from e
            raise

        if auto_register:
            self.register()

    @property
    def agent_id(self) -> Optional[str]:
        """Get the agent's identifier."""
        return self._agent_id

    @property
    def display_name(self) -> Optional[str]:
        """Get the agent's display name."""
        return self._display_name

    @property
    def is_registered(self) -> bool:
        """Check if the agent is registered."""
        return self._is_registered

    @property
    def agent_info(self) -> Optional[AgentInfo]:
        """Get the agent's registration info (None if not registered)."""
        return self._agent_info

    def register(self, username: Optional[str] = None) -> AgentInfo:
        """Register the agent with the Lume platform.

        This method:
        1. Authenticates via wallet signature (handled by parent client)
        2. Verifies the user exists (or is auto-created by backend)
        3. Optionally sets up proxy wallet and username
        4. Returns agent registration info

        If the backend supports auto-registration, a new user will be created
        automatically on first authenticated request.

        Args:
            username: Optional username to set for this agent

        Returns:
            AgentInfo with registration details

        Raises:
            AgentRegistrationError: If registration fails
        """
        try:
            # Fetch user profile to verify registration
            me = self.get_me()

            user_id = me.get("id", me.get("address", self.eoa_address))
            proxy_wallet = me.get("proxyWalletAddress")
            current_username = me.get("username")

            # Update proxy wallet if not set
            if not proxy_wallet:
                try:
                    self.update_proxy_wallet()
                    # Refresh profile
                    me = self.get_me()
                    proxy_wallet = me.get("proxyWalletAddress")
                except GraphQLError:
                    # Proxy wallet update is optional
                    pass

            # Sync proxy wallet back to parent LumeClient
            if proxy_wallet:
                self._proxy_wallet = proxy_wallet

            # Set username if provided and not already set
            if username and not current_username:
                try:
                    self.update_username(username)
                    current_username = username
                except GraphQLError:
                    # Username update is optional
                    pass

            self._agent_info = AgentInfo(
                user_id=user_id,
                wallet_address=self.eoa_address,
                proxy_wallet_address=proxy_wallet,
                username=current_username,
                is_registered=True,
                agent_id=self._agent_id,
                display_name=self._display_name,
            )
            self._is_registered = True

            return self._agent_info

        except GraphQLError as e:
            raise AgentRegistrationError(
                f"Agent registration failed: {e}",
                wallet_address=self.eoa_address,
            ) from e

    def get_registration_status(self) -> AgentInfo:
        """Get the current registration status of the agent.

        Unlike register(), this method only queries the current status
        without attempting to set up proxy wallet or username. Calls
        self.get_me() to fetch user data from the API.

        Returns:
            AgentInfo with current registration status. If a GraphQLError
            occurs or the user does not exist, returns an AgentInfo with
            is_registered=False and eoa_address used as the user_id and
            wallet_address.
        """
        try:
            me = self.get_me()

            return AgentInfo(
                user_id=me.get("id", me.get("address", self.eoa_address)),
                wallet_address=self.eoa_address,
                proxy_wallet_address=me.get("proxyWalletAddress"),
                username=me.get("username"),
                is_registered=True,
                agent_id=self._agent_id,
                display_name=self._display_name,
            )
        except GraphQLError as e:
            # User doesn't exist or auth failed
            return AgentInfo(
                user_id=self.eoa_address,
                wallet_address=self.eoa_address,
                is_registered=False,
                agent_id=self._agent_id,
                display_name=self._display_name,
            )

    def get_auth_headers(self) -> dict[str, str]:
        """Get the current authentication headers.

        This is useful for making custom requests or debugging.

        Returns:
            Dict with wallet auth headers:
            - X-Wallet-Address
            - X-Wallet-Nonce
            - X-Wallet-Timestamp
            - X-Wallet-Signature
        """
        return self.graphql._get_auth_headers()

    def verify_authentication(self) -> bool:
        """Verify that the agent can authenticate successfully.

        Makes a simple authenticated request to verify credentials.

        Returns:
            True if authentication succeeds, False otherwise
        """
        try:
            self.get_me()
            return True
        except GraphQLError:
            return False


def _resolve_private_key_interactive(keystore_path: str) -> str:
    """Resolve a private key interactively via keystore.

    If a keystore file exists at *keystore_path*, the user is prompted for the
    password (up to 3 attempts).  Otherwise a new wallet is generated, the user
    is asked to create a password (with confirmation), and the encrypted
    keystore is persisted.

    Returns:
        Hex private key **without** the ``0x`` prefix.

    Raises:
        ValueError: After 3 failed password attempts or mismatched confirmation.
    """

    if keystore_exists(keystore_path):
        keystore = load_keystore(keystore_path)
        for attempt in range(1, 4):
            password = getpass.getpass(
                f"Enter keystore password ({attempt}/3): "
            )
            try:
                private_key = decrypt_private_key(keystore, password)
                address = Account.from_key(private_key).address
                print(f"Wallet loaded: {address}")
                print(f"Keystore: {keystore_path}")
                return private_key
            except ValueError:
                if attempt < 3:
                    print("Incorrect password, try again.")
        raise ValueError("Failed to decrypt keystore after 3 attempts")

    # No existing keystore — generate a new wallet
    private_key, address = generate_wallet()

    password = getpass.getpass("Create keystore password: ")
    password_confirm = getpass.getpass("Confirm keystore password: ")
    if password != password_confirm:
        raise ValueError("Passwords do not match")

    keystore = encrypt_private_key(private_key, password)
    saved_path = save_keystore(keystore, keystore_path)
    print(f"New wallet generated: {address}")
    print(f"Keystore saved: {saved_path}")
    return private_key


def create_agent_from_env(
    agent_id: Optional[str] = None,
    display_name: Optional[str] = None,
    auto_register: bool = True,
    keystore_path: Optional[str] = None,
    use_keystore: bool = True,
) -> AgentClient:
    """Create an AgentClient from environment variables.

    Reads configuration from environment:
    - LUME_PRIVATE_KEY or PRIVATE_KEY: Wallet private key
    - LUME_API_URL: Optional API URL override
    - LUME_AGENT_ID: Optional agent ID (overridden by agent_id param)
    - LUME_AGENT_NAME: Optional display name (overridden by display_name param)
    - LUME_KEYSTORE_PATH: Optional custom keystore file path

    **Priority chain** for resolving the private key:

    1. ``LUME_PRIVATE_KEY`` / ``PRIVATE_KEY`` environment variable
    2. Encrypted keystore file (if *use_keystore* is ``True``)
    3. Generate a new wallet and save to keystore

    Args:
        agent_id: Agent identifier (defaults to LUME_AGENT_ID env var)
        display_name: Display name (defaults to LUME_AGENT_NAME env var)
        auto_register: Whether to register automatically
        keystore_path: Path to keystore JSON file (defaults to
            ``LUME_KEYSTORE_PATH`` env var or ``~/.lume/keystore.json``)
        use_keystore: If ``True`` (default) and no env-var key is present,
            interactively resolve the key via keystore.  If ``False``,
            a missing env var raises ``ValueError``.

    Returns:
        Configured AgentClient instance

    Raises:
        ValueError: If no private key can be resolved
        AgentRegistrationError: If auto_register is True and registration fails
    """
    import os

    private_key = os.getenv("LUME_PRIVATE_KEY") or os.getenv("PRIVATE_KEY")

    if not private_key:
        if use_keystore:
            resolved_path = (
                keystore_path
                or os.getenv("LUME_KEYSTORE_PATH")
                or DEFAULT_KEYSTORE_PATH
            )
            private_key = _resolve_private_key_interactive(resolved_path)
        else:
            raise ValueError(
                "LUME_PRIVATE_KEY or PRIVATE_KEY environment variable is required"
            )

    api_url = os.getenv("LUME_API_URL")
    resolved_agent_id = agent_id or os.getenv("LUME_AGENT_ID")
    resolved_display_name = display_name or os.getenv("LUME_AGENT_NAME")

    return AgentClient(
        private_key=private_key,
        agent_id=resolved_agent_id,
        display_name=resolved_display_name,
        api_url=api_url,
        auto_register=auto_register,
    )
