"""The addresses under /api, one module for each subject."""

from fastapi import APIRouter

from . import activity, approvals, chats, crew, data, library, meetings, memory, tasks

router = APIRouter(prefix="/api")
for module in (activity, crew, chats, meetings, tasks, approvals, library, memory, data):
    router.include_router(module.router)
