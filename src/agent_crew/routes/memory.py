"""Short facts that the crew keeps in mind."""

from fastapi import APIRouter

from .common import NO_CONTENT, App, Note

router = APIRouter(prefix="/memory")


@router.get("")
def memory(app: App):
    return app.store.all("memory")


@router.post("", status_code=201)
def remember(app: App, body: Note):
    note = app.store.add("memory", text=body.text)
    app.changed("memory")
    return note


@router.delete("/{note_id}", **NO_CONTENT)
def forget(app: App, note_id: str):
    app.store.delete("memory", note_id)
    app.changed("memory")
