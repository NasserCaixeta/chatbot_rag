import asyncio
import os

import asyncpg
import httpx
import pytest
from redis.asyncio import Redis
from sqlalchemy import text

os.environ["RAG_ENVIRONMENT"] = "test"
os.environ["RAG_DATABASE_URL"] = "postgresql+asyncpg://rag:rag@localhost:5432/rag_test"
os.environ["RAG_REDIS_BROKER_URL"] = "redis://localhost:6379/0"
os.environ["RAG_REDIS_CACHE_URL"] = "redis://localhost:6379/15"
os.environ["RAG_QDRANT_URL"] = "http://localhost:6333"
os.environ["RAG_QDRANT_COLLECTION"] = "ancient_greece_test"
os.environ["RAG_UPLOAD_DIR"] = "/tmp/chatbot-rag-test-uploads"


@pytest.fixture(scope="session")
def prepare_test_database():
    from chatbot_rag.db import Base, dispose_engine, engine
    from chatbot_rag import models  # noqa: F401

    async def prepare() -> None:
        connection = await asyncpg.connect(
            user="rag", password="rag", host="localhost", port=5432, database="postgres"
        )
        try:
            exists = await connection.fetchval(
                "SELECT 1 FROM pg_database WHERE datname = 'rag_test'"
            )
            if exists is None:
                await connection.execute("CREATE DATABASE rag_test")
        finally:
            await connection.close()
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    asyncio.run(prepare())
    yield
    asyncio.run(dispose_engine())


@pytest.fixture
async def clean_database(prepare_test_database):
    from chatbot_rag.db import engine

    redis = Redis.from_url(os.environ["RAG_REDIS_CACHE_URL"], decode_responses=True)
    await redis.flushdb()
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE idempotency_records, jobs, documents, messages, "
                "conversations, refresh_tokens, users CASCADE"
            )
        )
    yield
    await redis.flushdb()
    await redis.aclose()


@pytest.fixture
async def client(clean_database):
    from chatbot_rag.main import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


async def _register_and_login(client, *, name: str, email: str) -> dict[str, str]:
    password = "correct horse battery staple"
    registration = await client.post(
        "/api/v1/auth/register",
        json={
            "name": name,
            "email": email,
            "password": password,
            "education_level": "high_school",
        },
    )
    assert registration.status_code == 201
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.fixture
async def student_headers(client) -> dict[str, str]:
    return await _register_and_login(client, name="Helena", email="helena@example.com")


@pytest.fixture
async def second_student_headers(client) -> dict[str, str]:
    return await _register_and_login(client, name="Nikos", email="nikos@example.com")


@pytest.fixture
async def admin_headers(client) -> dict[str, str]:
    from chatbot_rag.auth.security import hash_password
    from chatbot_rag.db import SessionFactory
    from chatbot_rag.models import EducationLevel, User, UserRole

    async with SessionFactory() as session:
        session.add(
            User(
                name="Admin",
                email="admin@example.com",
                password_hash=hash_password("correct horse battery staple"),
                role=UserRole.ADMIN,
                education_level=EducationLevel.UNIVERSITY,
            )
        )
        await session.commit()
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "correct horse battery staple"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}
