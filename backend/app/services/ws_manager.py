import json
from fastapi import WebSocket
from app.core.config import settings
from app.core.database import redis_client
from app.services.template_service import template_service

PLAYER_COLORS = [
    "#EF4444",  # Vermelho
    "#3B82F6",  # Azul
    "#10B981",  # Verde
    "#F59E0B",  # Amarelo
    "#8B5CF6",  # Roxo
    "#EC4899",  # Rosa
]


class RoomConnectionManager:
    def __init__(self):
        self.active_rooms: dict[str, dict[str, dict]] = {}

    def _pick_color(self, room_id: str) -> str:
        used_colors = {
            conn["color"] for conn in self.active_rooms.get(room_id, {}).values()
        }
        for color in PLAYER_COLORS:
            if color not in used_colors:
                return color
        return PLAYER_COLORS[0]

    async def get_round_state(self, room_id: str) -> dict:
        raw = await redis_client.get(f"room:{room_id}:round")
        if not raw:
            return {"status": "idle"}
        return json.loads(raw)

    async def connect(
        self, websocket: WebSocket, room_id: str, user_id: str, username: str
    ) -> tuple[bool, str]:
        if room_id not in self.active_rooms:
            self.active_rooms[room_id] = {}

        if user_id not in self.active_rooms[room_id]:
            if len(self.active_rooms[room_id]) >= settings.MAX_USERS_PER_ROOM:
                return False, "Sala cheia (máximo de 6 pessoas)."

        await websocket.accept()

        color = self._pick_color(room_id)
        self.active_rooms[room_id][user_id] = {
            "ws": websocket,
            "username": username,
            "color": color,
        }

        redis_users_key = f"room:{room_id}:users"
        await redis_client.sadd(redis_users_key, user_id)
        await redis_client.expire(redis_users_key, 21600)

        round_state = await self.get_round_state(room_id)
        strokes_raw = await redis_client.lrange(f"room:{room_id}:strokes", 0, -1)
        all_strokes = [json.loads(s) for s in strokes_raw]

        # Durante o desenho cego, envia apenas os traços do próprio jogador ao reconectar
        if round_state.get("status") == "drawing":
            visible_history = [s for s in all_strokes if s.get("user_id") == user_id]
        else:
            visible_history = all_strokes

        round_payload = {
            "status": round_state.get("status", "idle"),
            "source": round_state.get("source"),
            "format": round_state.get("format"),
            "svg_content": round_state.get("svg_content"),
            "image_url": round_state.get("image_url"),
            "my_assignment": round_state.get("assignments", {}).get(user_id),
        }

        await websocket.send_json(
            {
                "type": "room_init",
                "self": {"user_id": user_id, "username": username, "color": color},
                "users": self.get_room_users(room_id),
                "history": visible_history,
                "round": round_payload,
            }
        )

        await self.broadcast(
            room_id,
            {
                "type": "user_joined",
                "user": {"user_id": user_id, "username": username, "color": color},
                "users": self.get_room_users(room_id),
            },
            exclude_user_id=user_id,
        )
        return True, "Conectado"

    async def disconnect(self, room_id: str, user_id: str):
        if room_id in self.active_rooms and user_id in self.active_rooms[room_id]:
            del self.active_rooms[room_id][user_id]
            await redis_client.srem(f"room:{room_id}:users", user_id)

            if not self.active_rooms[room_id]:
                del self.active_rooms[room_id]
            else:
                await self.broadcast(
                    room_id,
                    {
                        "type": "user_left",
                        "user_id": user_id,
                        "users": self.get_room_users(room_id),
                    },
                )

    def get_room_users(self, room_id: str) -> list[dict]:
        return [
            {
                "user_id": uid,
                "username": info["username"],
                "color": info["color"],
            }
            for uid, info in self.active_rooms.get(room_id, {}).items()
        ]

    async def start_round(self, room_id: str):
        user_ids = list(self.active_rooms.get(room_id, {}).keys())
        if not user_ids:
            return

        # Limpa os traços da rodada anterior
        await self.clear_board(room_id)

        # Gera o template e o mapa de divisão para os jogadores atuais
        tpl = await template_service.generate_round_template(user_ids)

        round_state = {
            "status": "drawing",
            "source": tpl["source"],
            "format": tpl["format"],
            "svg_content": tpl["svg_content"],
            "image_url": tpl["image_url"],
            "assignments": tpl["assignment"],
        }

        await redis_client.set(
            f"room:{room_id}:round", json.dumps(round_state), ex=21600
        )

        # Envia individualmente para cada jogador com a sua respectiva fatia
        connections = list(self.active_rooms.get(room_id, {}).items())
        for uid, info in connections:
            try:
                await info["ws"].send_json(
                    {
                        "type": "round_started",
                        "round": {
                            "status": "drawing",
                            "source": tpl["source"],
                            "format": tpl["format"],
                            "svg_content": tpl["svg_content"],
                            "image_url": tpl["image_url"],
                            "my_assignment": tpl["assignment"].get(uid),
                        },
                    }
                )
            except Exception:
                pass

    async def reveal_round(self, room_id: str):
        round_state = await self.get_round_state(room_id)
        round_state["status"] = "reveal"

        await redis_client.set(
            f"room:{room_id}:round", json.dumps(round_state), ex=21600
        )

        strokes_raw = await redis_client.lrange(f"room:{room_id}:strokes", 0, -1)
        all_strokes = [json.loads(s) for s in strokes_raw]

        await self.broadcast(
            room_id,
            {
                "type": "round_revealed",
                "history": all_strokes,
            },
        )

    async def save_stroke(self, room_id: str, stroke_data: dict):
        key = f"room:{room_id}:strokes"
        await redis_client.rpush(key, json.dumps(stroke_data))
        await redis_client.ltrim(key, -8000, -1)
        await redis_client.expire(key, 21600)

    async def clear_board(self, room_id: str):
        await redis_client.delete(f"room:{room_id}:strokes")

    async def broadcast(
        self, room_id: str, message: dict, exclude_user_id: str | None = None
    ):
        connections = list(self.active_rooms.get(room_id, {}).items())
        for uid, info in connections:
            if exclude_user_id and uid == exclude_user_id:
                continue
            try:
                await info["ws"].send_json(message)
            except Exception:
                pass


manager = RoomConnectionManager()
