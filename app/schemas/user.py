import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

from app.schemas.validators import (
    email_address_validator,
    password_validator,
    username_validator,
)


class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        return username_validator(v)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        return email_address_validator(v)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return password_validator(v)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    email: str
    created_at: datetime
