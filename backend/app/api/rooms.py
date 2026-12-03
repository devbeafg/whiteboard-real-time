import secrets
import string
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db, redis_client
from app.models.tables import Room, User
from app.schemas.dto import RoomCreate, RoomResponse

router = APIRouter(prefix="/rooms", tags=["Rooms"])


def generate_invite_code(length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


async def get_room_active_count(room_id: str) -> int:
    return await redis_client.scard(f"room:{room_id}:users")


@router.post("", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
async def create_room(
    payload: RoomCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    code = generate_invite_code()
    room = Room(
        name=payload.name,
        invite_code=code,
        is_private=payload.is_private,
        owner_id=current_user.id,
    )
    db.add(room)
    await db.commit()
    await db.refresh(room)

    return RoomResponse(
        id=room.id,
        name=room.name,
        invite_code=room.invite_code,
        is_private=room.is_private,
        owner_id=room.owner_id,
        active_users=0,
        max_users=settings.MAX_USERS_PER_ROOM,
    )


@router.get("/public", response_model=list[RoomResponse])
async def list_public_rooms(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Room).where(Room.is_private == False).order_by(Room.created_at.desc())
    rooms = (await db.execute(stmt)).scalars().all()

    response = []
    for room in rooms:
        active = await get_room_active_count(room.id)
        response.append(
            RoomResponse(
                id=room.id,
                name=room.name,
                invite_code=room.invite_code,
                is_private=room.is_private,
                owner_id=room.owner_id,
                active_users=active,
                max_users=settings.MAX_USERS_PER_ROOM,
            )
        )
    return response


@router.get("/join/{invite_code}", response_model=RoomResponse)
async def get_room_by_code(
    invite_code: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Room).where(Room.invite_code == invite_code.upper())
    room = (await db.execute(stmt)).scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Sala não encontrada")

    active = await get_room_active_count(room.id)
    if active >= settings.MAX_USERS_PER_ROOM:
        raise HTTPException(status_code=403, detail="Sala cheia (máximo de 6 pessoas)")

    return RoomResponse(
        id=room.id,
        name=room.name,
        invite_code=room.invite_code,
        is_private=room.is_private,
        owner_id=room.owner_id,
        active_users=active,
        max_users=settings.MAX_USERS_PER_ROOM,
    )
