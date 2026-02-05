"""Set up your Lume account.

Initializes the client, registers/updates the proxy wallet on-chain,
sets a username, and prints the resulting profile.

Usage:
    export PRIVATE_KEY="0x..."
    export USERNAME="my_username"       # optional, defaults to "lume_user"
    python examples/02_setup_account.py
"""

import os

from lume import LumeClient


def main():
    """Register proxy wallet, set username, and display profile."""
    private_key = os.getenv("PRIVATE_KEY", "")
    username = os.getenv("USERNAME", "lume_user")

    if not private_key:
        raise ValueError("PRIVATE_KEY environment variable is required")

    print("Initializing Lume client...")
    client = LumeClient(private_key=private_key)
    print(f"  EOA address   : {client.eoa_address}")
    print(f"  Proxy wallet  : {client.proxy_wallet}")

    # Register / update proxy wallet
    print("\nUpdating proxy wallet...")
    ok = client.update_proxy_wallet()
    print(f"  Proxy wallet updated: {ok}")

    # Set username
    print(f"\nSetting username to '{username}'...")
    ok = client.update_username(username)
    print(f"  Username updated: {ok}")

    # Display profile
    print("\nFetching profile...")
    me = client.get_me()
    for key, value in me.items():
        print(f"  {key:<25s}: {value}")


if __name__ == "__main__":
    main()
