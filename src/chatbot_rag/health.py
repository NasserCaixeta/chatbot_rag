import asyncio
import ipaddress

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from qdrant_client import AsyncQdrantClient
from redis.asyncio import Redis
from sqlalchemy import text

from chatbot_rag.config import get_settings
from chatbot_rag.db import SessionFactory

router = APIRouter(tags=["health"])


async def check_postgres() -> None:
    async with asyncio.timeout(2):
        async with SessionFactory() as session:
            await session.execute(text("SELECT 1"))


async def check_redis() -> None:
    redis = Redis.from_url(get_settings().redis_cache_url)
    try:
        async with asyncio.timeout(2):
            await redis.ping()
    finally:
        await redis.aclose()


async def check_qdrant() -> None:
    client = AsyncQdrantClient(url=get_settings().qdrant_url, timeout=2)
    try:
        async with asyncio.timeout(2):
            await client.get_collections()
    finally:
        await client.close()


@router.get("/health/live")
async def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
async def readiness() -> JSONResponse:
    names = ("postgres", "redis", "qdrant")
    results = await asyncio.gather(
        check_postgres(), check_redis(), check_qdrant(), return_exceptions=True
    )
    dependencies = {
        name: "unavailable" if isinstance(result, BaseException) else "ok"
        for name, result in zip(names, results, strict=True)
    }
    ready = all(status == "ok" for status in dependencies.values())
    return JSONResponse(
        {"status": "ok" if ready else "unavailable", "dependencies": dependencies},
        status_code=200 if ready else 503,
    )


def _is_private_client(request: Request) -> bool:
    if request.client is None:
        return False
    try:
        address = ipaddress.ip_address(request.client.host)
    except ValueError:
        return False
    return address.is_private or address.is_loopback


async def metrics(request: Request) -> Response:
    if not _is_private_client(request):
        return JSONResponse({"detail": "forbidden"}, status_code=403)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
