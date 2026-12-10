from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, field_validator

NAME_MAX_LENGTH = 100


class UserBase(BaseModel):
    email: EmailStr
    username: str


class UserCreate(UserBase):
    password: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    username: Optional[str] = None
    # Omitted = unchanged; null or "" = cleared (stored as "")
    first_name: Optional[str] = None
    last_name: Optional[str] = None

    @field_validator("first_name", "last_name")
    @classmethod
    def _clean_name(cls, value: Optional[str]) -> str:
        # collapse whitespace; control characters aren't a name
        value = " ".join((value or "").split())
        if any(not ch.isprintable() for ch in value):
            raise ValueError("Tiene caracteres no válidos")
        if len(value) > NAME_MAX_LENGTH:
            raise ValueError(f"Máximo {NAME_MAX_LENGTH} caracteres")
        return value


class UserRead(UserBase):
    id: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    has_password: bool
    google_linked: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class GoogleLogin(BaseModel):
    # the ID token Google Identity Services hands the frontend
    credential: str


class GoogleToken(Token):
    # True when this sign-in created the account, so the frontend can show the onboarding
    is_new_user: bool = False


class TokenData(BaseModel):
    user_id: Optional[str] = None

