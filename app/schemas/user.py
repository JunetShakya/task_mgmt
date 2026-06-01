from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, field_validator
import re

from app.schemas.role import RoleResponse


class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150, examples=["Jane Doe"])
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not re.search(r"[a-z]", v):
            raise ValueError("Password must contain at least one lowercase letter.")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit.")
        return v


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserBriefResponse(BaseModel):
    """Minimal user info embedded in other responses."""
    id: int
    full_name: str
    email: str

    model_config = {"from_attributes": True}


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: str
    is_active: bool
    role: RoleResponse
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=150)
    is_active: bool | None = None
