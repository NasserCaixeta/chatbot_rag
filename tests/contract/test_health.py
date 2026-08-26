import httpx
import pytest

from chatbot_rag.main import create_app


@pytest.mark.asyncio
async def test_liveness_does_not_depend_on_external_services() -> None:
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_readiness_returns_503_when_a_dependency_fails(monkeypatch) -> None:
    async def healthy() -> None:
        return None

    async def unavailable() -> None:
        raise ConnectionError("database unavailable")

    monkeypatch.setattr("chatbot_rag.health.check_postgres", unavailable)
    monkeypatch.setattr("chatbot_rag.health.check_redis", healthy)
    monkeypatch.setattr("chatbot_rag.health.check_qdrant", healthy)
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "dependencies": {"postgres": "unavailable", "redis": "ok", "qdrant": "ok"},
    }


@pytest.mark.asyncio
async def test_readiness_reports_local_dependencies_healthy(client) -> None:
    response = await client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "dependencies": {"postgres": "ok", "redis": "ok", "qdrant": "ok"},
    }


@pytest.mark.asyncio
async def test_metrics_are_available_only_from_private_networks() -> None:
    app = create_app()
    private = httpx.ASGITransport(app=app, client=("127.0.0.1", 123))
    async with httpx.AsyncClient(transport=private, base_url="http://test") as client:
        response = await client.get("/metrics")
    assert response.status_code == 200
    assert "chatbot_http_requests_total" in response.text

    public = httpx.ASGITransport(app=app, client=("8.8.8.8", 123))
    async with httpx.AsyncClient(transport=public, base_url="http://test") as client:
        response = await client.get("/metrics")
    assert response.status_code == 403
