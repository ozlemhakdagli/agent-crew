"""The user's answers to what the crew proposes."""

from fastapi import APIRouter
from pydantic import BaseModel

from ..approvals import decide, everything, with_origin
from .common import App, Due, Owner, text_of

router = APIRouter(prefix="/approvals")


class Decision(BaseModel):
    accept: bool
    title: text_of(300) | None = None
    text: text_of(40000) | None = None
    due: Due | None = None
    owner: Owner | None = None


@router.get("")
def approvals(app: App):
    return with_origin(app.store, everything(app.store))


@router.post("/{approval_id}")
def answer(app: App, approval_id: str, body: Decision):
    item = decide(app.store, app.library, approval_id, body.accept, body.model_dump(exclude={"accept"}))
    app.changed("approvals")
    return item
