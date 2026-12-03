from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.core.security import decode_access_token
from app.models.tables import Room
from app.services.ws_manager import manager

router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/{room_id}")
async def whiteboard_ws(
    websocket: WebSocket,
    room_id: str,
    token: str = Query(...),
):
    # 1. Valida o JWT no handshake
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    user_id: str = payload["sub"]
    username: str = payload.get("username", "Player")

    # 2. Confirma se a sala existe no banco
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Room).where(Room.id == room_id))
        room = result.scalar_one_or_none()
        if not room:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

    # 3. Tenta conectar respeitando o limite de 6 jogadores
    connected, reason = await manager.connect(websocket, room_id, user_id, username)
    if not connected:
        await websocket.accept()
        await websocket.send_json({"type": "error", "detail": reason})
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    # 4. Loop de eventos em tempo real
    try:
        while True:
            data = await websocket.receive_json()
            event_type = data.get("type")

            if event_type == "draw":
                stroke_payload = {
                    "type": "draw",
                    "user_id": user_id,
                    "x0": data["x0"],
                    "y0": data["y0"],
                    "x1": data["x1"],
                    "y1": data["y1"],
                    "color": data.get("color", "#000000"),
                    "size": data.get("size", 3),
                }
                await manager.save_stroke(room_id, stroke_payload)
                await manager.broadcast(room_id, stroke_payload, exclude_user_id=user_id)

            elif event_type == "cursor_move":
                await manager.broadcast(
                    room_id,
                    {
                        "type": "cursor_move",
                        "user_id": user_id,
                        "username": username,
                        "x": data["x"],
                        "y": data["y"],
                    },
                    exclude_user_id=user_id,
                )

            elif event_type == "clear":
                await manager.clear_board(room_id)
                await manager.broadcast(
                    room_id,
                    {"type": "clear", "by": username},
                    exclude_user_id=user_id,
                )

    except WebSocketDisconnect:
        await manager.disconnect(room_id, user_id)
    except Exception:
        await manager.disconnect(room_id, user_id)
