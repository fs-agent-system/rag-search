from fastapi import FastAPI

from .config import settings
from .routers import admin, health, index, search, translate


def create_app() -> FastAPI:
    app = FastAPI(title="Hermes RAG API", version=settings.app_version)
    app.include_router(health.router)
    app.include_router(index.router)
    app.include_router(search.router)
    app.include_router(translate.router)
    app.include_router(admin.router)
    return app


app = create_app()
