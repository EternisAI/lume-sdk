"""Generate a new wallet keypair.

Creates a fresh Ethereum private key and address that can be used
with the Lume SDK.  No network connection required.

Usage:
    python examples/01_generate_wallet.py
"""

from lume import generate_wallet


def main():
    """Generate and display a new wallet."""
    private_key, address = generate_wallet()

    print("New wallet generated")
    print(f"  Private key : {private_key}")
    print(f"  Address     : {address}")
    print()
    print("Save the private key securely. You will need it to sign orders.")
    print("Export it for later examples:")
    print(f'  export PRIVATE_KEY="{private_key}"')


if __name__ == "__main__":
    main()
