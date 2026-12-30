"""Everything the app remembers, in one SQLite file: a kind, an id and a JSON body."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from .messages import NotFound


def now() -> str:
    return datetime.now().isoformat(timespec="milliseconds")


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("pragma secure_delete = on")  # deleted text is overwritten in the file
        with self._lock, self._db:
            self._db.execute(
                "create table if not exists items (kind text, id text, created text, body text, primary key (kind, id))"
            )

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        """Nobody else reads or writes until the block ends."""
        with self._lock:
            yield

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def add(self, kind: str, /, **body) -> dict:
        item = {"id": uuid.uuid4().hex, "created": now(), **body}
        self._write(kind, item)
        return item

    def _write(self, kind: str, item: dict) -> None:
        row = (kind, item["id"], item["created"], json.dumps(item, ensure_ascii=False))
        with self._lock, self._db:
            self._db.execute("insert or replace into items values (?, ?, ?, ?)", row)

    def find(self, kind: str, item_id: str) -> dict | None:
        with self._lock:
            row = self._db.execute("select body from items where kind = ? and id = ?", (kind, item_id)).fetchone()
        return json.loads(row[0]) if row else None

    def get(self, kind: str, item_id: str) -> dict:
        item = self.find(kind, item_id)
        if item is None:
            raise NotFound("not_found")
        return item

    def update(self, kind: str, item_id: str, /, **changes) -> dict:
        with self._lock:
            item = {**self.get(kind, item_id), **changes}
            self._write(kind, item)
        return item

    def append(self, kind: str, item_id: str, field: str, *more: dict) -> dict:
        """Add to a list inside an item without losing what others added meanwhile."""
        with self._lock:
            return self.update(kind, item_id, **{field: [*self.get(kind, item_id)[field], *more]})

    def put(self, kind: str, item_id: str, /, **body) -> dict:
        """Keep one item under a fixed id, such as the settings of an agent."""
        item = {"id": item_id, "created": now(), **body}
        self._write(kind, item)
        return item

    def delete(self, kind: str, item_id: str) -> None:
        with self._lock, self._db:
            if not self._db.execute("delete from items where kind = ? and id = ?", (kind, item_id)).rowcount:
                raise NotFound("not_found")

    def clear(self, kind: str, field: str = "", value: str = "") -> None:
        """Delete every item of a kind, or only those with this value in a field."""
        query = "delete from items where kind = ? and (? = '' or json_extract(body, '$.' || ?) = ?)"
        with self._lock, self._db:
            self._db.execute(query, (kind, field, field or "id", value))

    def count(self, kind: str) -> int:
        with self._lock:
            return self._db.execute("select count(*) from items where kind = ?", (kind,)).fetchone()[0]

    def all(self, kind: str, limit: int = -1, since: str = "") -> list[dict]:
        """Newest first. Without a limit nothing is left out."""
        query = "select body from items where kind = ? and created >= ? order by created desc, rowid desc limit ?"
        with self._lock:
            return [json.loads(row[0]) for row in self._db.execute(query, (kind, since, limit)).fetchall()]
