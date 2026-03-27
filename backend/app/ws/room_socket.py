from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.ws.event_broker import broker


router = APIRouter(tags=["ws"])


@router.websocket("/ws/rooms/{room_id}")
async def room_socket(websocket: WebSocket, room_id: str, viewer_id: str | None = None, view: str = "spectator"):
    await broker.connect(room_id, websocket)
    try:
        await websocket.send_json({"type": "connected", "room_id": room_id, "viewer_id": viewer_id, "view": view})
        while True:
            message = await websocket.receive_json()
            if message.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        broker.disconnect(room_id, websocket)

