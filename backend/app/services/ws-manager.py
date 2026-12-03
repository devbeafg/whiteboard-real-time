import json
from fastapi import WebSocket
from app.core.config import settings
from app.core.database import redis_client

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
        # { room_id: { user_id: {"ws": WebSocket, "username": str, "color": str} } }
        self.active_rooms: dict[str, dict[str, dict]] = {}

    def _pick_color(self, room_id: str) -> str:
        used_colors = {
            conn["color"] for conn in self.active_rooms.get(room_id, {}).values()
        }
        for color in PLAYER_COLORS:
            if color not in used_colors:
                return color
        return PLAYER_COLORS[0]

    async def connect(
        self, websocket: WebSocket, room_id: str, user_id: str, username: str
    ) -> tuple[bool, str]:
        if room_id not in self.active_rooms:
            self.active_rooms[room_id] = {}

        # Se o usuário já tinha uma aba aberta na mesma sala, substitui a conexão antiga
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

        # Registra presença no Redis (com TTL de segurança de 6h)
        redis_users_key = f"room:{room_id}:users"
        await redis_client.sadd(redis_users_key, user_id)
        await redis_client.expire(redis_users_key, 21600)

        # 1. Envia o estado atual do quadro + lista de participantes para quem acabou de entrar
        strokes_raw = await redis_client.lrange(f"room:{room_id}:strokes", 0, -1)
        history = [json.loads(s) for s in strokes_raw]

        await websocket.send_json(
            {
                "type": "room_init",
                "self": {"user_id": user_id, "username": username, "color": color},
                "users": self.get_room_users(room_id),
                "history": history,
            }
        )

        # 2. Avisa os outros participantes da sala que um novo jogador entrou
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

    async def save_stroke(self, room_id: str, stroke_data: dict):
        key = f"room:{room_id}:strokes"
        await redis_client.rpush(key, json.dumps(stroke_data))
        await redis_client.ltrim(key, -5000, -1)  # Limita a 5.000 segmentos na memória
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
