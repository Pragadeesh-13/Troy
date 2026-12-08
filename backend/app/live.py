"""Passive per-thread fan-out; subscribers never run the agent themselves."""
import asyncio
from collections import defaultdict


class ThreadFeed:
    def __init__(self):
        self.subscribers: dict[str, set[asyncio.Queue]] = defaultdict(set)
        self.revisions: dict[str, int] = defaultdict(int)

    def subscribe(self, thread_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=256)
        self.subscribers[thread_id].add(queue)
        return queue

    def unsubscribe(self, thread_id: str, queue: asyncio.Queue) -> None:
        self.subscribers[thread_id].discard(queue)
        if not self.subscribers[thread_id]:
            self.subscribers.pop(thread_id, None)

    def publish(self, thread_id: str, event: str, payload: dict) -> None:
        self.revisions[thread_id] += 1
        revision = self.revisions[thread_id]
        for queue in self.subscribers.get(thread_id, ()):
            try:
                queue.put_nowait((revision, event, payload))
            except asyncio.QueueFull:
                while not queue.empty():
                    queue.get_nowait()
                queue.put_nowait((revision, "resync", {}))


thread_feed = ThreadFeed()
