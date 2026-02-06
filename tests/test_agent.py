"""
Tests for agent registration and authentication.

These tests verify:
1. AgentClient initialization and configuration
2. AgentInfo dataclass structure
3. Agent registration flow
4. Auth header generation
"""

import os
from unittest.mock import MagicMock, patch

import pytest
from eth_account import Account

from lume.agent import AgentClient, AgentInfo, AgentRegistrationError, create_agent_from_env
from lume.exceptions import GraphQLError


# Test constants
TEST_PRIVATE_KEY = "0x" + "1" * 64
TEST_WALLET = Account.from_key(TEST_PRIVATE_KEY).address


class TestAgentInfo:
    """Tests for AgentInfo dataclass."""

    def test_agent_info_creation(self):
        """Test creating an AgentInfo instance."""
        info = AgentInfo(
            user_id="user-123",
            wallet_address="0x1234567890abcdef1234567890abcdef12345678",
            proxy_wallet_address="0xproxy",
            username="test_bot",
            is_registered=True,
            agent_id="my-agent",
            display_name="My Agent",
        )

        assert info.user_id == "user-123"
        assert info.wallet_address == "0x1234567890abcdef1234567890abcdef12345678"
        assert info.proxy_wallet_address == "0xproxy"
        assert info.username == "test_bot"
        assert info.is_registered is True
        assert info.agent_id == "my-agent"
        assert info.display_name == "My Agent"

    def test_agent_info_defaults(self):
        """Test AgentInfo default values."""
        info = AgentInfo(
            user_id="user-123",
            wallet_address="0x1234",
        )

        assert info.proxy_wallet_address is None
        assert info.username is None
        assert info.is_registered is False
        assert info.agent_id is None
        assert info.display_name is None

    def test_agent_info_repr_registered(self):
        """Test AgentInfo repr for registered agent."""
        info = AgentInfo(
            user_id="user-123",
            wallet_address="0x1234",
            is_registered=True,
            display_name="My Bot",
        )

        repr_str = repr(info)
        assert "My Bot" in repr_str
        assert "registered" in repr_str

    def test_agent_info_repr_not_registered(self):
        """Test AgentInfo repr for unregistered agent."""
        info = AgentInfo(
            user_id="user-123",
            wallet_address="0x12345678901234567890",
            is_registered=False,
        )

        repr_str = repr(info)
        assert "not registered" in repr_str
        assert "0x12345678..." in repr_str


class TestAgentRegistrationError:
    """Tests for AgentRegistrationError exception."""

    def test_error_with_wallet_address(self):
        """Test error creation with wallet address."""
        error = AgentRegistrationError(
            "Registration failed",
            wallet_address="0x1234",
        )

        assert "Registration failed" in str(error)
        assert error.wallet_address == "0x1234"

    def test_error_without_wallet_address(self):
        """Test error creation without wallet address."""
        error = AgentRegistrationError("Network error")

        assert "Network error" in str(error)
        assert error.wallet_address is None

    def test_error_is_graphql_error(self):
        """Test that AgentRegistrationError inherits from GraphQLError."""
        error = AgentRegistrationError("test")

        assert isinstance(error, GraphQLError)


class TestAgentClientInit:
    """Tests for AgentClient initialization."""

    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    def test_init_with_agent_metadata(self, mock_fetch):
        """Test initialization with agent ID and display name."""
        mock_fetch.return_value = "0xproxy"

        agent = AgentClient(
            private_key=TEST_PRIVATE_KEY,
            agent_id="test-agent",
            display_name="Test Agent",
            auto_register=False,
        )

        assert agent.agent_id == "test-agent"
        assert agent.display_name == "Test Agent"
        assert agent.eoa_address.lower() == TEST_WALLET.lower()
        assert agent.is_registered is False
        assert agent.agent_info is None

    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    def test_init_without_metadata(self, mock_fetch):
        """Test initialization without agent metadata."""
        mock_fetch.return_value = "0xproxy"

        agent = AgentClient(
            private_key=TEST_PRIVATE_KEY,
            auto_register=False,
        )

        assert agent.agent_id is None
        assert agent.display_name is None

    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    def test_init_wraps_graphql_error(self, mock_fetch):
        """Test that GraphQL errors during init are wrapped properly."""
        mock_fetch.side_effect = GraphQLError("user not found")

        with pytest.raises(AgentRegistrationError) as exc_info:
            AgentClient(
                private_key=TEST_PRIVATE_KEY,
                auto_register=False,
            )

        assert "auto-registration" in str(exc_info.value).lower()


class TestAgentClientRegister:
    """Tests for AgentClient.register() method."""

    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    @patch("lume.client.LumeClient.get_me")
    @patch("lume.client.LumeClient.update_proxy_wallet")
    @patch("lume.client.LumeClient.update_username")
    def test_register_success(
        self, mock_username, mock_proxy, mock_me, mock_fetch
    ):
        """Test successful agent registration."""
        mock_fetch.return_value = "0xproxy"
        mock_me.return_value = {
            "id": "user-123",
            "address": TEST_WALLET,
            "proxyWalletAddress": "0xproxy",
            "username": None,
        }
        mock_proxy.return_value = True
        mock_username.return_value = True

        agent = AgentClient(
            private_key=TEST_PRIVATE_KEY,
            agent_id="test-agent",
            display_name="Test Agent",
            auto_register=False,
        )

        info = agent.register(username="test_bot")

        assert info.is_registered is True
        assert info.user_id == "user-123"
        assert info.wallet_address.lower() == TEST_WALLET.lower()
        assert info.agent_id == "test-agent"
        assert info.display_name == "Test Agent"
        assert agent.is_registered is True
        assert agent.agent_info is not None

    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    @patch("lume.client.LumeClient.get_me")
    def test_register_handles_graphql_error(self, mock_me, mock_fetch):
        """Test that registration errors are wrapped properly."""
        mock_fetch.return_value = "0xproxy"
        mock_me.side_effect = GraphQLError("Authentication failed")

        agent = AgentClient(
            private_key=TEST_PRIVATE_KEY,
            auto_register=False,
        )

        with pytest.raises(AgentRegistrationError) as exc_info:
            agent.register()

        assert "Authentication failed" in str(exc_info.value)
        assert exc_info.value.wallet_address.lower() == TEST_WALLET.lower()


class TestAgentClientStatus:
    """Tests for AgentClient.get_registration_status() method."""

    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    @patch("lume.client.LumeClient.get_me")
    def test_status_when_registered(self, mock_me, mock_fetch):
        """Test getting status for registered agent."""
        mock_fetch.return_value = "0xproxy"
        mock_me.return_value = {
            "id": "user-123",
            "address": TEST_WALLET,
            "proxyWalletAddress": "0xproxy",
            "username": "test_bot",
        }

        agent = AgentClient(
            private_key=TEST_PRIVATE_KEY,
            agent_id="test-agent",
            auto_register=False,
        )

        status = agent.get_registration_status()

        assert status.is_registered is True
        assert status.user_id == "user-123"
        assert status.username == "test_bot"
        assert status.agent_id == "test-agent"

    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    @patch("lume.client.LumeClient.get_me")
    def test_status_when_not_registered(self, mock_me, mock_fetch):
        """Test getting status for unregistered agent."""
        mock_fetch.return_value = "0xproxy"
        mock_me.side_effect = GraphQLError("user not found")

        agent = AgentClient(
            private_key=TEST_PRIVATE_KEY,
            auto_register=False,
        )

        status = agent.get_registration_status()

        assert status.is_registered is False
        assert status.wallet_address.lower() == TEST_WALLET.lower()


class TestAgentClientAuth:
    """Tests for AgentClient authentication methods."""

    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    @patch("lume.graphql.AuthenticatedGraphQLClient._get_auth_headers")
    def test_get_auth_headers(self, mock_headers, mock_fetch):
        """Test getting authentication headers."""
        mock_fetch.return_value = "0xproxy"
        mock_headers.return_value = {
            "X-Wallet-Address": TEST_WALLET,
            "X-Wallet-Nonce": "test-nonce",
            "X-Wallet-Timestamp": "123456789",
            "X-Wallet-Signature": "0xsig",
        }

        agent = AgentClient(
            private_key=TEST_PRIVATE_KEY,
            auto_register=False,
        )

        headers = agent.get_auth_headers()

        assert "X-Wallet-Address" in headers
        assert "X-Wallet-Nonce" in headers
        assert "X-Wallet-Timestamp" in headers
        assert "X-Wallet-Signature" in headers

    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    @patch("lume.client.LumeClient.get_me")
    def test_verify_authentication_success(self, mock_me, mock_fetch):
        """Test successful authentication verification."""
        mock_fetch.return_value = "0xproxy"
        mock_me.return_value = {"id": "user-123"}

        agent = AgentClient(
            private_key=TEST_PRIVATE_KEY,
            auto_register=False,
        )

        assert agent.verify_authentication() is True

    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    @patch("lume.client.LumeClient.get_me")
    def test_verify_authentication_failure(self, mock_me, mock_fetch):
        """Test failed authentication verification."""
        mock_fetch.return_value = "0xproxy"
        mock_me.side_effect = GraphQLError("Unauthorized")

        agent = AgentClient(
            private_key=TEST_PRIVATE_KEY,
            auto_register=False,
        )

        assert agent.verify_authentication() is False


class TestCreateAgentFromEnv:
    """Tests for create_agent_from_env() helper function."""

    @patch.dict(os.environ, {
        "PRIVATE_KEY": TEST_PRIVATE_KEY,
        "LUME_AGENT_ID": "env-agent",
        "LUME_AGENT_NAME": "Env Agent",
    })
    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    @patch("lume.client.LumeClient.get_me")
    def test_create_from_env(self, mock_me, mock_fetch):
        """Test creating agent from environment variables."""
        mock_fetch.return_value = "0xproxy"
        mock_me.return_value = {
            "id": "user-123",
            "proxyWalletAddress": "0xproxy",
        }

        agent = create_agent_from_env(auto_register=False)

        assert agent.agent_id == "env-agent"
        assert agent.display_name == "Env Agent"

    @patch.dict(os.environ, {"LUME_PRIVATE_KEY": TEST_PRIVATE_KEY})
    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    def test_lume_private_key_env(self, mock_fetch):
        """Test using LUME_PRIVATE_KEY env var."""
        mock_fetch.return_value = "0xproxy"

        agent = create_agent_from_env(auto_register=False)

        assert agent.eoa_address.lower() == TEST_WALLET.lower()

    @patch.dict(os.environ, {}, clear=True)
    def test_missing_private_key_raises(self):
        """Test that missing private key raises ValueError."""
        # Clear any existing env vars
        os.environ.pop("PRIVATE_KEY", None)
        os.environ.pop("LUME_PRIVATE_KEY", None)

        with pytest.raises(ValueError) as exc_info:
            create_agent_from_env()

        assert "PRIVATE_KEY" in str(exc_info.value)

    @patch.dict(os.environ, {"PRIVATE_KEY": TEST_PRIVATE_KEY})
    @patch("lume.client.LumeClient._fetch_proxy_wallet")
    def test_override_env_with_params(self, mock_fetch):
        """Test that function params override env vars."""
        mock_fetch.return_value = "0xproxy"
        os.environ["LUME_AGENT_ID"] = "env-agent"

        agent = create_agent_from_env(
            agent_id="param-agent",
            auto_register=False,
        )

        assert agent.agent_id == "param-agent"
