from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from chatbot_rag.models import EducationLevel, UserRole


def normalize_email(value: str) -> str:
    normalized = value.strip().casefold()
    if normalized.count("@") != 1 or "." not in normalized.rsplit("@", 1)[1]:
        raise ValueError("invalid email address")
    return normalized


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(max_length=320)
    password: str = Field(min_length=12, max_length=128)
    education_level: EducationLevel

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("name cannot be blank")
        return cleaned

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return normalize_email(value)


class AdminCreateRequest(RegisterRequest):
    pass


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return normalize_email(value)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=32, max_length=512)


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=12, max_length=128)


class ProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    education_level: EducationLevel | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("name cannot be blank")
        return cleaned


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: str
    role: UserRole
    education_level: EducationLevel


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

