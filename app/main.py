"""FastAPI application factory and ASGI entry point."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router
from app.api.schemas import HealthResponse
from app.config import AppConfig, load_config
from app.db import Database
from app.storage.items import ItemStore


def create_app(config: AppConfig | None = None) -> FastAPI:
    resolved_config = config or load_config()
    database = Database(resolved_config.database_path)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database.initialize()
        app.state.db = database
        yield

    application = FastAPI(
        title="Knowledge Database",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.config = resolved_config
    application.state.db = database
    application.state.item_store = ItemStore(resolved_config.originals_dir)
    application.include_router(router)

    @application.get("/healthz", response_model=HealthResponse, tags=["health"])
    def healthz() -> HealthResponse:
        return HealthResponse()

    return application


app = create_app()
