from fastapi import FastAPI

from chatbot_rag.auth.router import admin_router, auth_router, users_router
from chatbot_rag.chat.router import router as chat_router
from chatbot_rag.conversations.router import router as conversations_router
from chatbot_rag.documents.router import router as documents_router
from chatbot_rag.jobs.router import router as jobs_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="Ancient Greece Student Chatbot",
        version="0.1.0",
        openapi_url="/openapi.json",
    )
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(users_router, prefix="/api/v1")
    app.include_router(admin_router, prefix="/api/v1")
    app.include_router(conversations_router, prefix="/api/v1")
    app.include_router(chat_router, prefix="/api/v1")
    app.include_router(jobs_router, prefix="/api/v1")
    app.include_router(documents_router, prefix="/api/v1")
    return app


app = create_app()
