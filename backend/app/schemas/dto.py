from datetime import datetime
from pydantic import BaseModel, EmailStr, Field


# --- Auth & Users ---
class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=30)
    email: EmailStr
    password: str = Field(..., min_length=6)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: str
    username: str
    email: EmailStr
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Rooms ---
class RoomCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=60)
    is_private: bool = False


class RoomResponse(BaseModel):
    id: str
    name: str
    invite_code: str
    is_private: bool
    owner_id: str
    active_users: int = 0
    max_users: int = 6

    class Config:
        from_attributes = True
