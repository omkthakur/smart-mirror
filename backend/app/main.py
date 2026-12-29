"""Smart Mirror – AI virtual trial-room backend."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import __version__, jobs
from .config import get_settings
from .db import init_db
from .routes import admin, kiosk, share, system
from .seed import seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(*, start_workers: bool = True) -> FastAPI:
    settings = get_settings()
    settings.catalog_media_dir.mkdir(parents=True, exist_ok=True)
    settings.private_media_dir.mkdir(parents=True, exist_ok=True)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        init_db()
        seed(settings.seed_samples)
        if start_workers:
            jobs.start_workers()
            jobs.purge_expired()
        yield
        if start_workers:
            jobs.stop_workers()

    app = FastAPI(title="Smart Mirror – AI Virtual Trial Room", version=__version__, lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=False,
                       allow_methods=["*"], allow_headers=["*"])
    for r in (system.router, kiosk.router, share.router, admin.router):
        app.include_router(r)
    # Catalogue imagery only. Customer photos live under media/private and are never mounted.
    app.mount("/media/catalog", StaticFiles(directory=settings.catalog_media_dir), name="catalog-media")
    return app


app = create_app()
