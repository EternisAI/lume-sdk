"""Browse events and markets.

Lists active events, picks the first one, and shows its markets with
outcome prices from the order book.

Usage:
    export PRIVATE_KEY="0x..."
    python examples/03_browse_markets.py
"""

import os

from lume import LumeClient, from_atomic


def main():
    """List events, then drill into the first event's markets."""
    private_key = os.getenv("PRIVATE_KEY", "")
    if not private_key:
        raise ValueError("PRIVATE_KEY environment variable is required")

    client = LumeClient(private_key=private_key)

    # Fetch active events
    print("Fetching active events...")
    events = client.get_all_events(first=5, status="ACTIVE")
    print(f"Found {len(events)} event(s)\n")

    if not events:
        print("No active events found.")
        return

    for i, event in enumerate(events):
        print(f"  {i + 1}. {event.title}  [{event.category}]")
    print()

    # Drill into the first event
    event = events[0]
    print(f"Event: {event.title}")
    print(f"  ID       : {event.id}")
    print(f"  Status   : {event.status}")
    print(f"  Category : {event.category}")
    print(f"  Markets  : {len(event.markets)}")
    print()

    for market in event.markets:
        question = market.question or market.slug or market.id
        print(f"  Market: {question}")
        print(f"    ID: {market.id}")

        # Fetch order books for this market
        try:
            books = client.get_orderbooks(market.id)
            for book in books:
                bid = book.best_bid
                ask = book.best_ask
                bid_str = f"${from_atomic(int(bid.price))}" if bid else "--"
                ask_str = f"${from_atomic(int(ask.price))}" if ask else "--"
                mid_str = f"${book.mid_price}" if book.mid_price else "--"
                print(
                    f"    {book.outcome.label:<6s}  "
                    f"bid={bid_str}  ask={ask_str}  mid={mid_str}"
                )
        except Exception as e:
            print(f"    (could not fetch orderbook: {e})")
        print()


if __name__ == "__main__":
    main()
