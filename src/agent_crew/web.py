"""The web service: puts the parts together and serves the page."""

from __future__ import annotations

import mimetypes
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .jobs import recover
from .library import MAX_FILE_BYTES, Library
from .llm import HttpChatModel, ServiceUnavailable
from .messages import AppError, Message, NotFound
from .routes import router
from .runs import Hub, Runner
from .security import secure
from .services import Services
from .settings import Settings, load_settings
from .sources import SearchFunction, search_openalex
from .store import Store

STATIC = Path(__file__).parent / "static"
# The Windows registry can map these to text/plain, and browsers then refuse to run the page.
for kind, ending in (("text/javascript", ".js"), ("text/css", ".css"), ("image/svg+xml", ".svg")):
    mimetypes.add_type(kind, ending)


@asynccontextmanager
async def _lifespan(app: FastAPI):
    yield
    await run_in_threadpool(app.state.services.runner.close)


async def _show_error(request: Request, error: AppError) -> JSONResponse:
    status = 404 if isinstance(error, NotFound) else 503 if isinstance(error, ServiceUnavailable) else 422
    return JSONResponse({"error": error.message.both()}, status_code=status)


async def _show_bad_input(request: Request, error: RequestValidationError) -> JSONResponse:
    return JSONResponse({"error": Message("invalid").both()}, status_code=422)  # the input is not echoed


def create_app(settings: Settings | None = None, model=None, papers: SearchFunction | None = None) -> FastAPI:
    settings = settings or load_settings()
    store, hub = Store(settings.data_dir / "crew.db"), Hub()
    recover(store)

    # The usual /docs page loads scripts from another server, so only the plain description is served.
    app = FastAPI(
        title="Agent Crew", openapi_url="/api/openapi.json", docs_url=None, redoc_url=None, lifespan=_lifespan
    )
    app.state.services = Services(
        settings=settings,
        model=model or HttpChatModel(settings),
        papers=papers or partial(search_openalex, api_key=settings.openalex_api_key),
        store=store,
        library=Library(settings.data_dir / "library"),
        hub=hub,
        runner=Runner(store, hub),
    )
    secure(app, "/api/library", MAX_FILE_BYTES + 1)
    app.add_exception_handler(AppError, _show_error)
    app.add_exception_handler(RequestValidationError, _show_bad_input)
    app.include_router(router)
    app.mount("/", StaticFiles(directory=STATIC, html=True))
    return app
