"""In-process notifications. Persisted activity is the source of truth."""
import asyncio
from fastapi import WebSocket


class ActivityBus:
    def __init__(self):
        self.clients: set[WebSocket] = set()

    async def publish(self, event: dict):
        async def send(client):
            try:
                await asyncio.wait_for(client.send_json(event), timeout=2)
            except Exception:
                self.clients.discard(client)
        await asyncio.gather(*(send(client) for client in tuple(self.clients)))
