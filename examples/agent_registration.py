"""Agent registration example.

Demonstrates how to register and authenticate an autonomous trading agent
on the Lume platform without using Privy or frontend authentication.

The agent uses EIP-712 wallet signature authentication:
1. Agent signs a challenge with its private key
2. Backend validates signature and creates/returns user record
3. Agent can now trade using all LumeClient methods

Usage:
    # Generate a new wallet for your agent
    python examples/01_generate_wallet.py

    # Then register the agent
    export PRIVATE_KEY="0x..."
    export LUME_AGENT_ID="my-trading-bot"
    export LUME_AGENT_NAME="My Trading Bot v1.0"
    python examples/agent_registration.py

Note:
    For this to work, the backend must support auto-registration of new
    wallets. See agent-registration-without-frontend.md for backend
    setup instructions.
"""

import os
import sys

from lume import (
    AgentClient,
    AgentRegistrationError,
    OrderArgs,
    OrderSide,
    create_agent_from_env,
    from_atomic,
    generate_wallet,
)


def demonstrate_manual_setup():
    """Demonstrate manual agent setup with explicit configuration."""
    print("=" * 60)
    print("Method 1: Manual Agent Setup")
    print("=" * 60)

    private_key = os.getenv("PRIVATE_KEY", "")
    if not private_key:
        print("\nNo PRIVATE_KEY set. Generating a new wallet for demo...")
        private_key, address = generate_wallet()
        print(f"  Generated wallet: {address}")
        print(f"  Private key: {private_key[:10]}...{private_key[-6:]}")
        print("\n  Save this private key to use this agent!")
        print("  export PRIVATE_KEY='" + private_key + "'")

    # Create agent client with explicit configuration
    try:
        agent = AgentClient(
            private_key=private_key,
            agent_id="demo-agent-001",
            display_name="Demo Trading Agent",
            auto_register=False,  # We'll register manually
        )
        print(f"\nAgent initialized:")
        print(f"  EOA Address: {agent.eoa_address}")
        print(f"  Agent ID: {agent.agent_id}")
        print(f"  Display Name: {agent.display_name}")

    except AgentRegistrationError as e:
        print(f"\nAgent initialization failed: {e}")
        print("\nThis usually means:")
        print("  1. The backend doesn't support auto-registration yet")
        print("  2. Apply the backend changes from agent-registration-without-frontend.md")
        return None

    # Check registration status before registering
    print("\nChecking registration status...")
    status = agent.get_registration_status()
    print(f"  Registered: {status.is_registered}")
    if status.is_registered:
        print(f"  User ID: {status.user_id}")
        print(f"  Username: {status.username or '(not set)'}")

    # Register the agent
    print("\nRegistering agent...")
    try:
        info = agent.register(username="demo_bot")
        print(f"  Registration successful!")
        print(f"  User ID: {info.user_id}")
        print(f"  Wallet: {info.wallet_address}")
        print(f"  Proxy Wallet: {info.proxy_wallet_address or '(not set)'}")
        print(f"  Username: {info.username or '(not set)'}")
        return agent

    except AgentRegistrationError as e:
        print(f"  Registration failed: {e}")
        print("\n  Make sure the backend supports auto-registration.")
        return None


def demonstrate_env_setup():
    """Demonstrate agent setup from environment variables."""
    print("\n" + "=" * 60)
    print("Method 2: Agent Setup from Environment")
    print("=" * 60)

    print("\nReading configuration from environment:")
    print(f"  PRIVATE_KEY: {'set' if os.getenv('PRIVATE_KEY') else 'not set'}")
    print(f"  LUME_AGENT_ID: {os.getenv('LUME_AGENT_ID', '(not set)')}")
    print(f"  LUME_AGENT_NAME: {os.getenv('LUME_AGENT_NAME', '(not set)')}")

    try:
        # This reads PRIVATE_KEY, LUME_AGENT_ID, LUME_AGENT_NAME from env
        agent = create_agent_from_env(auto_register=True)
        print(f"\nAgent created and registered:")
        print(f"  {agent.agent_info}")
        return agent

    except ValueError as e:
        print(f"\nConfiguration error: {e}")
        return None

    except AgentRegistrationError as e:
        print(f"\nRegistration failed: {e}")
        return None


def demonstrate_trading(agent: AgentClient):
    """Demonstrate trading operations with the registered agent."""
    print("\n" + "=" * 60)
    print("Trading Operations")
    print("=" * 60)

    # Get account info
    print("\nFetching account info...")
    me = agent.get_me()
    print(f"  User ID: {me.get('id')}")
    print(f"  Username: {me.get('username', '(not set)')}")
    print(f"  Total Volume: ${me.get('totalVolume', 0)}")
    print(f"  Total Trades: {me.get('totalTrades', 0)}")

    # Get balance
    print("\nChecking balance...")
    balance = agent.get_balance()
    available = from_atomic(int(balance.get("available", "0")))
    print(f"  Available: ${available}")

    # Browse markets
    print("\nBrowsing active markets...")
    events = agent.get_all_events(first=3, status="ACTIVE")
    if not events:
        print("  No active markets found.")
        return

    for event in events[:3]:
        print(f"  - {event.title}")
        for market in event.markets[:2]:
            print(f"    Market: {market.question or market.slug}")
            print(f"    Outcomes: {[o.label for o in market.outcomes]}")

    # Example order (not placed - just showing the structure)
    if events and events[0].markets:
        market = events[0].markets[0]
        if market.outcomes:
            print("\nExample order (not placing):")
            order_args = OrderArgs(
                market_id=market.id,
                side=OrderSide.BUY,
                outcome=market.outcomes[0].label,
                price=0.50,
                size=10.0,
            )
            order_args.print_order()
            print("\n  To place this order, uncomment the following line:")
            print("  # response = agent.create_and_place_order(order_args)")


def demonstrate_auth_headers(agent: AgentClient):
    """Show how to get auth headers for custom requests."""
    print("\n" + "=" * 60)
    print("Authentication Headers")
    print("=" * 60)

    print("\nGetting fresh auth headers...")
    headers = agent.get_auth_headers()
    for key, value in headers.items():
        # Truncate long values for display
        display_value = value[:20] + "..." if len(value) > 20 else value
        print(f"  {key}: {display_value}")

    print("\nThese headers can be used for custom API requests.")
    print("Note: Each request needs fresh headers (nonce is single-use).")


def main():
    """Run the agent registration demonstration."""
    print("\n" + "=" * 60)
    print("LUME AGENT REGISTRATION DEMO")
    print("=" * 60)
    print("\nThis demo shows how autonomous agents can register and")
    print("authenticate with the Lume platform using wallet signatures.")
    print("\nNo Privy or frontend integration required!")

    # Try manual setup first
    agent = demonstrate_manual_setup()

    # If PRIVATE_KEY is set, also show env-based setup
    if os.getenv("PRIVATE_KEY") and agent:
        agent = demonstrate_env_setup() or agent

    # If we have a registered agent, demonstrate trading
    if agent and agent.is_registered:
        demonstrate_trading(agent)
        demonstrate_auth_headers(agent)

    print("\n" + "=" * 60)
    print("Demo complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
