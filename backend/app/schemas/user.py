from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import UserRole


class UserBase(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    role: UserRole = UserRole.receptionist
    is_active: bool = True


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserRead(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    must_change_password: bool = False

    @field_validator("must_change_password", mode="before")
    @classmethod
    def _unset_flag_is_false(cls, value: object) -> object:
        # Unflushed User objects carry None until the column default applies.
        return False if value is None else value
    created_at: datetime
    updated_at: datetime


class LoginFailureRead(BaseModel):
    """A failed sign-in for admin review. Deliberately omits the email fingerprint."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    reason: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
