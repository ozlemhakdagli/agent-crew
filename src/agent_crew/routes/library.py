"""The user's documents."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool

from ..export import document_file
from ..library import MAX_FILE_BYTES
from ..messages import AppError, NotFound
from .common import NO_CONTENT, App, word_file

router = APIRouter(prefix="/library")


@router.get("")
def documents(app: App):
    return app.library.items()


@router.post("", status_code=201)
async def add_document(app: App, request: Request, name: Annotated[str, Query(min_length=1, max_length=300)]):
    data = bytearray()
    async for part in request.stream():
        data += part
        if len(data) > MAX_FILE_BYTES:
            raise AppError("file_size", limit=MAX_FILE_BYTES // 1_000_000)
    await run_in_threadpool(app.library.add, name, bytes(data))
    app.changed("library")
    return app.library.items()


@router.get("/{document}")
def read_document(app: App, document: str):
    return app.library.text(document)


@router.get("/{document}/docx")
def document_word(app: App, document: str):
    found = app.library.text(document)
    name = Path(found["name"]).stem
    return word_file(name, document_file(name, found["text"]))


@router.delete("/{document}", **NO_CONTENT)
def delete_document(app: App, document: str):
    if not app.library.delete(document):
        raise NotFound("not_found")
    app.changed("library")
