from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from chatbot_rag.auth.router import admin_router, auth_router, users_router
from chatbot_rag.chat.router import router as chat_router
from chatbot_rag.conversations.router import router as conversations_router
from chatbot_rag.documents.router import router as documents_router
from chatbot_rag.health import metrics, router as health_router
from chatbot_rag.jobs.router import router as jobs_router
from chatbot_rag.config import get_settings
from chatbot_rag.observability import MetricsMiddleware, configure_logging
from chatbot_rag.security.middleware import RateLimitMiddleware, RequestIdMiddleware


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(
        title="Ancient Greece Student Chatbot",
        version="0.1.0",
        openapi_url="/openapi.json",
    )
    settings = get_settings()
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts.split(","))
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
    )
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(MetricsMiddleware)
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(users_router, prefix="/api/v1")
    app.include_router(admin_router, prefix="/api/v1")
    app.include_router(conversations_router, prefix="/api/v1")
    app.include_router(chat_router, prefix="/api/v1")
    app.include_router(jobs_router, prefix="/api/v1")
    app.include_router(documents_router, prefix="/api/v1")
    app.include_router(health_router, prefix="/api/v1")
    app.add_api_route("/metrics", metrics, methods=["GET"], include_in_schema=False)
    return app


app = create_app()
