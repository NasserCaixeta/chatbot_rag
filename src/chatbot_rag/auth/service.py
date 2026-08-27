import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chatbot_rag.auth.schemas import RegisterRequest, TokenPair
from chatbot_rag.auth.security import create_access_token, hash_password, verify_password
from chatbot_rag.config import get_settings
from chatbot_rag.models import RefreshToken, User, UserRole


class EmailAlreadyRegistered(Exception):
    pass


class InvalidCredentials(Exception):
    pass


def _refresh_digest(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


async def create_user(
    session: AsyncSession,
    request: RegisterRequest,
    *,
    role: UserRole = UserRole.STUDENT,
) -> User:
    user = User(
        name=request.name,
        email=request.email,
        password_hash=hash_password(request.password),
        role=role,
        education_level=request.education_level,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise EmailAlreadyRegistered from error
    await session.refresh(user)
    return user


async def authenticate(session: AsyncSession, email: str, password: str) -> User:
    user = await session.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(password, user.password_hash):
        raise InvalidCredentials
    return user


async def issue_tokens(session: AsyncSession, user: User) -> TokenPair:
    settings = get_settings()
    refresh_value = secrets.token_urlsafe(48)
    session.add(
        RefreshToken(
            user_id=user.id,
            token_hash=_refresh_digest(refresh_value),
            expires_at=datetime.now(UTC) + timedelta(days=settings.jwt_refresh_days),
        )
    )
    await session.commit()
    return TokenPair(
        access_token=create_access_token(user.id, user.role),
        refresh_token=refresh_value,
    )


async def rotate_refresh_token(session: AsyncSession, token: str) -> TokenPair:
    record = await session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == _refresh_digest(token),
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > datetime.now(UTC),
        )
    )
    if record is None:
        raise InvalidCredentials
    user = await session.get(User, record.user_id)
    if user is None:
        raise InvalidCredentials
    record.revoked_at = datetime.now(UTC)
    return await issue_tokens(session, user)


async def revoke_refresh_token(session: AsyncSession, token: str) -> None:
    record = await session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == _refresh_digest(token),
            RefreshToken.revoked_at.is_(None),
        )
    )
    if record is None:
        return
    record.revoked_at = datetime.now(UTC)
    await session.commit()
