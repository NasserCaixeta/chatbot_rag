import pytest

from chatbot_rag import worker_runtime


def test_run_async_task_disposes_engine_after_success(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[str] = []

    async def operation() -> str:
        events.append("operation")
        return "ok"

    async def dispose() -> None:
        events.append("dispose")

    monkeypatch.setattr(worker_runtime, "dispose_engine", dispose)

    assert worker_runtime.run_async_task(operation()) == "ok"
    assert events == ["operation", "dispose"]


def test_run_async_task_disposes_engine_after_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    disposed = False

    async def operation() -> None:
        raise RuntimeError("boom")

    async def dispose() -> None:
        nonlocal disposed
        disposed = True

    monkeypatch.setattr(worker_runtime, "dispose_engine", dispose)

    with pytest.raises(RuntimeError, match="boom"):
        worker_runtime.run_async_task(operation())

    assert disposed is True
