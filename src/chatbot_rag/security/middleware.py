from uuid import uuid4

import jwt
import structlog.contextvars
from redis.asyncio import Redis
from redis.exceptions import RedisError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from chatbot_rag.auth.security import decode_token
from chatbot_rag.config import get_settings
from chatbot_rag.security.rate_limit import RateLimiter


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        request.state.request_id = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            structlog.contextvars.clear_contextvars()


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        policy = self._policy(request)
        if policy is None:
            return await call_next(request)
        endpoint, limit, window = policy
        identity = self._identity(request)
        redis = Redis.from_url(get_settings().redis_cache_url, decode_responses=True)
        try:
            allowed = await RateLimiter(redis).allow(identity, endpoint, limit=limit, window_seconds=window)
        except RedisError:
            allowed = True
        finally:
            await redis.aclose()
        if not allowed:
            return JSONResponse({"detail": "rate limit exceeded"}, status_code=429,
                                headers={"Retry-After": str(window)})
        return await call_next(request)

    @staticmethod
    def _policy(request: Request) -> tuple[str, int, int] | None:
        path, method = request.url.path, request.method
        if method == "POST" and path.endswith("/messages"):
            return "chat", 20, 60
        if method == "POST" and path == "/api/v1/admin/documents":
            return "upload", 10, 3600
        if method == "POST" and path in {"/api/v1/auth/login", "/api/v1/auth/register"}:
            return "auth", 10, 60
        return None

    @staticmethod
    def _identity(request: Request) -> str:
        authorization = request.headers.get("Authorization", "")
        if authorization.startswith("Bearer "):
            try:
                return decode_token(authorization[7:], expected_type="access").sub
            except jwt.InvalidTokenError:
                pass
        return request.client.host if request.client else "unknown"
