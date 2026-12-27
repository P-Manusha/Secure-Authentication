import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

hits: dict[tuple[str, str], deque] = defaultdict(deque)


def rate_limit(request: Request) -> None:
    """10 requests per minute per IP and path. In memory: one process only."""
    now = time.monotonic()
    queue = hits[(request.client.host, request.url.path)]
    while queue and now - queue[0] > 60:
        queue.popleft()
    if len(queue) >= 10:
        raise HTTPException(429, "Too many requests. Wait a minute.")
    queue.append(now)
