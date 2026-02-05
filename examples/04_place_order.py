"""Place a buy order on a market.

Places a limit buy order for the specified market and outcome.

Usage:
    export PRIVATE_KEY="0x..."
    export MARKET_ID="<market-uuid>"
    export OUTCOME="YES"        # optional, defaults to YES
    python examples/04_place_order.py
"""

import os

from lume import LumeClient, OrderArgs, OrderSide


def main():
    """Place a limit buy order and display the result."""
    private_key = os.getenv("PRIVATE_KEY", "")
    market_id = os.getenv("MARKET_ID", "")
    outcome = os.getenv("OUTCOME", "YES")

    if not private_key:
        raise ValueError("PRIVATE_KEY environment variable is required")
    if not market_id:
        raise ValueError("MARKET_ID environment variable is required")

    client = LumeClient(private_key=private_key)
    print(f"EOA address  : {client.eoa_address}")
    print(f"Proxy wallet : {client.proxy_wallet}")

    # Build order
    order_args = OrderArgs(
        market_id=market_id,
        side=OrderSide.BUY,
        outcome=outcome,
        price=0.50,     # $0.50 per share
        size=10.0,      # 10 shares
    )
    order_args.print_order()

    # Submit
    print("\nPlacing order...")
    response = client.create_and_place_order(order_args)
    order_id = response["id"]
    print(f"  Order placed! ID: {order_id}")

    # Verify
    order = client.get_order(order_id)
    print(f"\n  Status         : {order.status}")
    print(f"  Price          : ${order.price_decimal}")
    print(f"  Shares         : {order.shares_decimal}")
    print(f"  Filled         : {order.filled_shares_decimal} ({order.fill_percentage:.1f}%)")
    print(f"  Created at     : {order.created_at}")


if __name__ == "__main__":
    main()
