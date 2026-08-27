import asyncio
from collections.abc import Awaitable
from typing import TypeVar

from chatbot_rag.db import dispose_engine


ResultT = TypeVar("ResultT")


async def _run_and_dispose(awaitable: Awaitable[ResultT]) -> ResultT:
    try:
        return await awaitable
    finally:
        # Celery invokes each synchronous task through a new asyncio.run().
        # Pooled asyncpg connections belong to the event loop that created them,
        # so none may survive for the next Celery task.
        await dispose_engine()


def run_async_task(awaitable: Awaitable[ResultT]) -> ResultT:
    return asyncio.run(_run_and_dispose(awaitable))
