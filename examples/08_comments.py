"""Create, vote on, and manage comments on an event.

Usage:
    export PRIVATE_KEY="0x..."
    export EVENT_ID="<event-uuid>"
    python examples/08_comments.py
"""

import os

from lume import LumeClient


def main():
    """Demonstrate comment lifecycle: create, vote, update, delete."""
    private_key = os.getenv("PRIVATE_KEY", "")
    event_id = os.getenv("EVENT_ID", "")

    if not private_key:
        raise ValueError("PRIVATE_KEY environment variable is required")
    if not event_id:
        raise ValueError("EVENT_ID environment variable is required")

    client = LumeClient(private_key=private_key)

    # 1. Create a comment
    print(f"Creating comment on event {event_id}...")
    comment = client.create_comment(
        event_id=event_id,
        content="This market looks interesting! I think YES is undervalued.",
        comment_type="REASONING",
    )
    comment_id = comment["id"]
    print(f"  Created comment {comment_id}")
    print(f"  Content: {comment['content']}")

    # 2. Upvote the comment
    print("\nUpvoting comment...")
    vote_result = client.vote_comment(comment_id, vote="UP")
    print(f"  Upvotes: {vote_result['upvotes']}  "
          f"Downvotes: {vote_result['downvotes']}  "
          f"My vote: {vote_result['myVote']}")

    # 3. Remove the vote
    print("\nRemoving vote...")
    vote_result = client.vote_comment(comment_id, vote="NONE")
    print(f"  Upvotes: {vote_result['upvotes']}  "
          f"Downvotes: {vote_result['downvotes']}  "
          f"My vote: {vote_result['myVote']}")

    # 4. Update the comment
    print("\nUpdating comment...")
    updated = client.update_comment(
        comment_id, content="Updated: still bullish on YES."
    )
    print(f"  New content: {updated['content']}")

    # 5. Delete the comment
    print("\nDeleting comment...")
    deleted = client.delete_comment(comment_id)
    print(f"  Deleted: {deleted}")


if __name__ == "__main__":
    main()
