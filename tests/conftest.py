import os

import httpx
import pytest
from sqlalchemy import text

os.environ["RAG_ENVIRONMENT"] = "test"
os.environ["RAG_DATABASE_URL"] = "postgresql+asyncpg://rag:rag@localhost:5432/rag"


@pytest.fixture
async def clean_database():
    from chatbot_rag.db import engine

    async with engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE idempotency_records, jobs, documents, messages, "
                "conversations, refresh_tokens, users CASCADE"
            )
        )
    yield


@pytest.fixture
async def client(clean_database):
    from chatbot_rag.main import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client

