from pydantic import BaseModel, Field
from datetime import datetime
from models.user import UserRole


class UserBase(BaseModel):
    name: str
    username: str
    role: UserRole = UserRole.DEVELOPER


class UserCreate(UserBase):
    password: str = Field(..., min_length=6)


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(UserBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
