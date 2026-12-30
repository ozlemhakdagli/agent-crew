"""Everything the app keeps, by group."""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..wipe import Group, count, wipe
from .common import NO_CONTENT, App

router = APIRouter(prefix="/data")


class DataChoice(BaseModel):
    groups: list[Group] = Field(min_length=1, max_length=10)


@router.get("")
def data(app: App):
    return count(app.store, app.library)


@router.post("/delete", **NO_CONTENT)
def delete_data(app: App, body: DataChoice):
    with app.runner.quiet():
        wipe(app.store, app.library, body.groups)
        app.hub.forget()
    app.changed("data")
