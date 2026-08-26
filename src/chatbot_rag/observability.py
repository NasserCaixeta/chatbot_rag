import logging
import time
from collections.abc import Mapping
from typing import Any

import structlog
from prometheus_client import Counter, Histogram
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

SENSITIVE_FIELDS = {
    "access_token", "answer", "authorization", "content", "file", "password",
    "question", "raw_file", "refresh_token", "token",
}

HTTP_REQUESTS = Counter(
    "chatbot_http_requests", "HTTP requests handled by the API.", ("method", "route", "status")
)
HTTP_LATENCY = Histogram(
    "chatbot_http_request_duration_seconds", "HTTP request duration.", ("method", "route")
)
QUEUE_DURATION = Histogram("chatbot_queue_duration_seconds", "Time jobs wait before processing.", ("kind",))
GENERATION_DURATION = Histogram("chatbot_generation_duration_seconds", "LLM generation duration.", ("provider",))
INGESTIONS = Counter("chatbot_ingestions", "Document ingestion outcomes.", ("outcome",))
JOB_RETRIES = Counter("chatbot_job_retries", "Retried background jobs.", ("kind",))
JOB_FAILURES = Counter("chatbot_job_failures", "Failed background jobs.", ("kind",))
INSUFFICIENT_EVIDENCE = Counter(
    "chatbot_insufficient_evidence_responses", "Answers declined due to insufficient evidence."
)
RETRIEVAL_SCORE = Histogram("chatbot_retrieval_score", "Similarity scores returned by retrieval.")
logger = structlog.get_logger(__name__)


def _redact(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            key: "[REDACTED]" if key.lower() in SENSITIVE_FIELDS else _redact(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact(item) for item in value]
    return value


def redact_event(_logger: Any, _method_name: str | None, event_dict: dict[str, Any]) -> dict[str, Any]:
    return _redact(event_dict)


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            redact_event,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = request.scope.get("route")
            route_name = getattr(route, "path", "unmatched")
            duration = time.perf_counter() - started
            HTTP_REQUESTS.labels(request.method, route_name, str(status)).inc()
            HTTP_LATENCY.labels(request.method, route_name).observe(duration)
            logger.info(
                "http_request_completed",
                method=request.method,
                route=route_name,
                status=status,
                duration_seconds=round(duration, 6),
            )
