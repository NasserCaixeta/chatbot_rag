from fastapi import FastAPI


def create_app() -> FastAPI:
    return FastAPI(
        title="Ancient Greece Student Chatbot",
        version="0.1.0",
        openapi_url="/openapi.json",
    )


app = create_app()
