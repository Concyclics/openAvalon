from __future__ import annotations

import asyncio
from collections import defaultdict


class RoomBroker:
    def __init__(self) -> None:
        self.connections: dict[str, set] = defaultdict(set)

    async def connect(self, room_id: str, websocket) -> None:
        await websocket.accept()
        self.connections[room_id].add(websocket)

    def disconnect(self, room_id: str, websocket) -> None:
        self.connections[room_id].discard(websocket)
        if not self.connections[room_id]:
            self.connections.pop(room_id, None)

    def publish(self, room_id: str, payload: dict) -> None:
        for websocket in list(self.connections.get(room_id, set())):
            asyncio.create_task(websocket.send_json(payload))


broker = RoomBroker()

