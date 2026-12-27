"""Deleting the user's data, group by group. The settings of the agents are not data and stay."""

from __future__ import annotations

from typing import Literal, get_args

from .library import Library
from .store import Store

Group = Literal["chats", "meetings", "tasks", "documents", "memory"]
# What the user counts as one item, and what else was written because of it.
ITEMS = {"chats": ("chat",), "meetings": ("meeting",), "tasks": ("task", "approval"), "memory": ("memory",)}
RUNS = {"chats": ("chat",), "meetings": ("meeting",), "tasks": ("task", "focus")}


def count(store: Store, library: Library) -> dict[str, int]:
    counts = {group: sum(store.count(kind) for kind in ITEMS.get(group, ())) for group in get_args(Group)}
    return {**counts, "documents": len(library.items())}


def wipe(store: Store, library: Library, groups: list[Group]) -> None:
    for group in groups:
        for kind in ITEMS.get(group, ()):
            store.clear(kind)
        for kind in RUNS.get(group, ()):
            store.clear("run", "kind", kind)  # titles and steps repeat what the user wrote
    if "tasks" in groups:
        store.clear("focus")
    if "documents" in groups:
        library.clear()
