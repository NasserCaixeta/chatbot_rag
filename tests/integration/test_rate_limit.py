import pytest
from redis.asyncio import Redis

from chatbot_rag.security.rate_limit import RateLimiter


@pytest.mark.asyncio
async def test_limit_rejects_request_after_quota() -> None:
    redis = Redis.from_url("redis://localhost:6379/1", decode_responses=True)
    await redis.flushdb()
    limiter = RateLimiter(redis)

    assert await limiter.allow("user-1", "chat", limit=2, window_seconds=60)
    assert await limiter.allow("user-1", "chat", limit=2, window_seconds=60)
    assert not await limiter.allow("user-1", "chat", limit=2, window_seconds=60)
    assert await limiter.allow("user-2", "chat", limit=2, window_seconds=60)
    await redis.aclose()


@pytest.mark.asyncio
async def test_auth_endpoint_returns_429_after_quota(client) -> None:
    payload = {"email": "nobody@example.com", "password": "wrong-password"}

    for _ in range(10):
        response = await client.post("/api/v1/auth/login", json=payload)
        assert response.status_code == 401

    response = await client.post("/api/v1/auth/login", json=payload)

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"
