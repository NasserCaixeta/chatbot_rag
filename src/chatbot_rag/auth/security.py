from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from pydantic import BaseModel
from pwdlib import PasswordHash

from chatbot_rag.config import get_settings
from chatbot_rag.models import UserRole

password_hash = PasswordHash.recommended()


class TokenClaims(BaseModel):
    sub: str
    role: UserRole
    type: str
    exp: datetime


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    return password_hash.verify(password, encoded)


def create_access_token(user_id: UUID, role: UserRole) -> str:
    settings = get_settings()
    payload = {
        "sub": str(user_id),
        "role": role.value,
        "type": "access",
        "exp": datetime.now(UTC) + timedelta(minutes=settings.jwt_access_minutes),
    }
    return jwt.encode(
        payload,
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )


def decode_token(token: str, expected_type: str) -> TokenClaims:
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=["HS256"],
    )
    claims = TokenClaims.model_validate(payload)
    if claims.type != expected_type:
        raise jwt.InvalidTokenError("unexpected token type")
    return claims
