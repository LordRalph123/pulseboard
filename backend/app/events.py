from __future__ import annotations

import asyncio
import json
from typing import Any, AsyncIterator, Dict, Set


class EventBroker:
    """In-process pub/sub broker for Server-Sent Events (SSE).

    Each connected client receives its own bounded asyncio.Queue so a slow
    consumer cannot block publishers or other connected dashboards.
    """

    def __init__(self, max_queue_size: int = 64) -> None:
        self._subscribers: Set[asyncio.Queue[str]] = set()
        self._max_queue_size = max_queue_size

    async def publish(self, event_type: str, payload: Dict[str, Any]) -> None:
        message = f"event: {event_type}\ndata: {json.dumps(payload)}\n\n"
        stale: list[asyncio.Queue[str]] = []
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(message)
            except asyncio.QueueFull:
                stale.append(queue)
        for queue in stale:
            self._subscribers.discard(queue)

    async def subscribe(self) -> AsyncIterator[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=self._max_queue_size)
        self._subscribers.add(queue)
        try:
            yield 'event: connected\ndata: {"status": "subscribed"}\n\n'
            while True:
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield message
                except asyncio.TimeoutError:
                    # SSE comment heartbeat keeps proxies and load balancers alive
                    yield ": keep-alive\n\n"
        finally:
            self._subscribers.discard(queue)

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)


broker = EventBroker()
