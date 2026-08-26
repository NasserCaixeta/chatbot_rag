import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chatbot_rag.config import get_settings
from chatbot_rag.idempotency.errors import IdempotencyConflict, InvalidIdempotencyKey
from chatbot_rag.models import IdempotencyRecord, Job

logger = logging.getLogger(__name__)
CreateOperation = Callable[[AsyncSession], Awaitable[tuple[Job, dict[str, Any]]]]


@dataclass(frozen=True)
class IdempotencyResult:
    job_id: UUID
    response_code: int
    result_reference: dict[str, Any]
    replayed: bool


class IdempotencyService:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis
        self._ttl = get_settings().idempotency_ttl_seconds

    async def execute(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        operation: str,
        key: str,
        fingerprint: str,
        create: CreateOperation,
    ) -> IdempotencyResult:
        self._validate_key(key)
        await self._reserve_fast(user_id, operation, key, fingerprint)

        existing = await self._find(session, user_id, operation, key)
        if existing is not None:
            return self._resolve(existing, fingerprint, replayed=True)

        job, result_reference = await create(session)
        record = IdempotencyRecord(
            user_id=user_id,
            operation=operation,
            key=key,
            request_hash=fingerprint,
            job_id=job.id,
            response_code=202,
            result_reference=result_reference,
            expires_at=datetime.now(UTC) + timedelta(days=7),
        )
        session.add(record)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            winner = await self._find(session, user_id, operation, key)
            if winner is None:
                raise
            return self._resolve(winner, fingerprint, replayed=True)
        return self._resolve(record, fingerprint, replayed=False)

    async def _reserve_fast(
        self,
        user_id: UUID,
        operation: str,
        key: str,
        fingerprint: str,
    ) -> None:
        redis_key = f"idem:{user_id}:{operation}:{key}"
        try:
            await self._redis.set(redis_key, fingerprint, nx=True, ex=self._ttl)
        except RedisError:
            logger.warning("redis idempotency reservation unavailable", exc_info=True)

    @staticmethod
    async def _find(
        session: AsyncSession,
        user_id: UUID,
        operation: str,
        key: str,
    ) -> IdempotencyRecord | None:
        return await session.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.user_id == user_id,
                IdempotencyRecord.operation == operation,
                IdempotencyRecord.key == key,
            )
        )

    @staticmethod
    def _resolve(
        record: IdempotencyRecord,
        fingerprint: str,
        *,
        replayed: bool,
    ) -> IdempotencyResult:
        if record.request_hash != fingerprint:
            raise IdempotencyConflict
        return IdempotencyResult(
            job_id=record.job_id,
            response_code=record.response_code,
            result_reference=record.result_reference or {},
            replayed=replayed,
        )

    @staticmethod
    def _validate_key(key: str) -> None:
        if not key.strip() or len(key) > 255:
            raise InvalidIdempotencyKey
