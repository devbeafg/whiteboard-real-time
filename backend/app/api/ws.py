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
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    user_id: str = payload["sub"]
    username: str = payload.get("username", "Player")

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Room).where(Room.id == room_id))
        room = result.scalar_one_or_none()
        if not room:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

    connected, reason = await manager.connect(websocket, room_id, user_id, username)
    if not connected:
        await websocket.accept()
        await websocket.send_json({"type": "error", "detail": reason})
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        while True:
            data = await websocket.receive_json()
            event_type = data.get("type")
            round_state = await manager.get_round_state(room_id)
            is_blind_drawing = round_state.get("status") == "drawing"

            if event_type == "start_round":
                await manager.start_round(room_id)

            elif event_type == "reveal_round":
                await manager.reveal_round(room_id)

            elif event_type == "draw":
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

                # Só transmite em tempo real se NÃO estiver em rodada cega
                if not is_blind_drawing:
                    await manager.broadcast(
                        room_id, stroke_payload, exclude_user_id=user_id
                    )

            elif event_type == "cursor_move":
                # Oculta cursores durante o desenho cego para não entregar a posição
                if not is_blind_drawing:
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
                if not is_blind_drawing:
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