"""Whether the model answers, what the crew is doing now and what it did."""

from typing import Annotated

from fastapi import APIRouter, Query

from ..jobs import start_focus
from ..overview import runs_of, today
from .common import NO_CONTENT, App, InLanguage

router = APIRouter()


@router.get("/status")
def status(app: App):
    return {"ready": app.model.available(), "model": app.settings.model}


@router.get("/activity")
def activity(app: App, after: int = 0, wait: Annotated[float, Query(ge=0, le=20)] = 0):
    return app.hub.after(after, wait)


@router.get("/runs")
def runs(app: App, day: Annotated[str, Query(pattern=r"^\d{4}-\d{2}-\d{2}$")] | None = None):
    return runs_of(app.store, day) if day else app.store.all("run", 100)


@router.post("/runs/{run_id}/stop", **NO_CONTENT)
def stop(app: App, run_id: str):
    app.store.get("run", run_id)
    app.runner.stop(run_id)


@router.get("/today")
def show_today(app: App):
    return today(app.store)


@router.post("/focus", status_code=202)
def focus(app: App, body: InLanguage):
    return start_focus(app, body.language)
