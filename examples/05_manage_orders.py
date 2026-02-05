"""Manage orders for a market.

Lists your open orders, displays their status, and cancels them.

Usage:
    export PRIVATE_KEY="0x..."
    export MARKET_ID="<market-uuid>"
    python examples/05_manage_orders.py
"""

import os

from lume import LumeClient, from_atomic


def main():
    """List open orders and cancel them."""
    private_key = os.getenv("PRIVATE_KEY", "")
    market_id = os.getenv("MARKET_ID", "")

    if not private_key:
        raise ValueError("PRIVATE_KEY environment variable is required")
    if not market_id:
        raise ValueError("MARKET_ID environment variable is required")

    client = LumeClient(private_key=private_key)

    # Fetch open orders
    print(f"Fetching orders for market {market_id}...")
    result = client.get_my_orders(market_id=market_id, status="OPEN")
    orders = result.get("orders", [])
    total = result.get("totalCount", 0)
    print(f"Found {total} open order(s)\n")

    if not orders:
        print("No open orders to manage.")
        return

    for o in orders:
        price = from_atomic(int(o["price"]))
        shares = from_atomic(int(o["shares"]))
        filled = from_atomic(int(o["filledShares"]))
        print(
            f"  {o['id']}  {o['side']:<4s}  "
            f"${price:.2f} x {shares:.1f}  "
            f"filled={filled:.1f}  status={o['status']}"
        )

    # Cancel all open orders on this market
    print(f"\nCancelling all open orders on market {market_id}...")
    resp = client.cancel_my_orders_by_market(market_id)
    print(f"  Cancelled {resp['cancelledCount']} order(s)")

    for co in resp.get("cancelledOrders", []):
        print(f"    {co['id']} -> {co['status']}")


if __name__ == "__main__":
    main()
