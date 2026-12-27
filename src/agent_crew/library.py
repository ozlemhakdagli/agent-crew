"""The user's own documents. They stay on this computer and are searched here, without a model or a server."""

from __future__ import annotations

import json
import math
import re
import threading
import uuid
from collections import Counter
from datetime import datetime
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from .messages import AppError, NotFound
from .sources import Source

MAX_FILE_BYTES = 20_000_000
MAX_PAGES = 2000
MAX_PIECE_CHARS = 1200
MAX_PIECES = 3000
K1, B = 1.5, 0.75  # the usual BM25 constants


def words(text: str) -> list[str]:
    """Lower-case words cut to five letters: a simple stem that works for Turkish endings and for English."""
    text = text.replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")
    return [word[:5] for word in re.findall(r"\w{2,}", text)]


def _pages(name: str, data: bytes) -> list[tuple[int | None, str]]:
    ending = Path(name).suffix.lower()
    if ending in (".txt", ".md"):
        try:
            return [(None, data.decode("utf-8-sig"))]
        except UnicodeDecodeError as error:
            raise AppError("encoding", name=name) from error
    if ending != ".pdf":
        raise AppError("file_type")
    try:
        pages = PdfReader(BytesIO(data)).pages
        if len(pages) > MAX_PAGES:
            raise AppError("too_many_pages", limit=MAX_PAGES)
        return [(number, page.extract_text() or "") for number, page in enumerate(pages, 1)]
    except AppError:
        raise
    except Exception as error:  # a broken PDF can fail in many ways inside the reader
        raise AppError("unreadable", name=name) from error


def _pieces(text: str) -> list[str]:
    """Paragraphs joined up to the limit; a longer paragraph is cut at a space."""
    pieces, current = [], ""
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = re.sub(r"\s+", " ", paragraph).strip()
        while len(paragraph) > MAX_PIECE_CHARS:
            cut = paragraph.rfind(" ", 0, MAX_PIECE_CHARS)
            cut = cut if cut > 0 else MAX_PIECE_CHARS
            pieces, current = [*pieces, *filter(None, [current]), paragraph[:cut]], ""
            paragraph = paragraph[cut:].strip()
        if len(current) + len(paragraph) > MAX_PIECE_CHARS:
            pieces, current = [*pieces, current], ""
        current = f"{current} {paragraph}".strip()
    return [piece for piece in [*pieces, current] if piece]


def _joined(pieces: list[dict]) -> str:
    return "\n\n".join(piece["text"] for piece in pieces)


class Library:
    def __init__(self, folder: Path):
        self._folder = folder
        self._lock = threading.Lock()
        self._documents: dict[str, dict] | None = None

    def _load(self) -> dict[str, dict]:
        """Read once, then keep in memory. A damaged file is skipped, not deleted."""
        with self._lock:
            if self._documents is None:
                self._documents = {}
                for path in sorted(self._folder.glob("*.json")):
                    try:
                        document = json.loads(path.read_text(encoding="utf-8"))
                        self._documents[path.stem] = self._prepare(document)
                    except (OSError, ValueError, KeyError, TypeError):
                        continue
            return dict(self._documents)

    @staticmethod
    def _prepare(document: dict) -> dict:
        counts = [Counter(words(f"{document['name']} {piece['text']}")) for piece in document["pieces"]]
        return {**document, "counts": counts}

    def items(self) -> list[dict]:
        items = [
            {"id": key, "name": item["name"], "added": item["added"], "pieces": len(item["pieces"])}
            for key, item in self._load().items()
        ]
        return sorted(items, key=lambda item: item["added"], reverse=True)

    def add(self, name: str, data: bytes) -> str:
        name = re.split(r"[\\/]", name)[-1].strip()[:200]
        if len(data) > MAX_FILE_BYTES:
            raise AppError("file_size", limit=MAX_FILE_BYTES // 1_000_000)
        pieces = [{"page": page, "text": piece} for page, text in _pages(name, data) for piece in _pieces(text)]
        if not pieces:
            raise AppError("no_text", name=name)
        document = {
            "name": name,
            "added": datetime.now().isoformat(timespec="microseconds"),
            "pieces": pieces[:MAX_PIECES],
            "text": "" if name.lower().endswith(".pdf") else data.decode("utf-8-sig"),
        }
        self._load()
        key = uuid.uuid4().hex
        with self._lock:
            self._folder.mkdir(parents=True, exist_ok=True)
            temporary = self._folder / f"{key}.tmp"
            temporary.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
            temporary.replace(self._folder / f"{key}.json")
            self._documents[key] = self._prepare(document)
        return key

    def text(self, key: str) -> dict:
        document = self._load().get(key)
        if document is None:
            raise NotFound("not_found")
        return {"id": key, "name": document["name"], "text": document.get("text") or _joined(document["pieces"])}

    def delete(self, key: str) -> bool:
        if key not in self._load():
            return False
        with self._lock:
            (self._folder / f"{key}.json").unlink(missing_ok=True)
            self._documents.pop(key, None)
        return True

    def clear(self) -> None:
        """Delete every document, damaged and half-written files too."""
        with self._lock:
            for path in [*self._folder.glob("*.json"), *self._folder.glob("*.tmp")]:
                path.unlink(missing_ok=True)
            self._documents = {}

    def search(self, query: str, limit: int = 5) -> list[Source]:
        """The best pieces by BM25. A piece that shares no word with the query is never returned."""
        pieces = [
            (key, number, item["name"], piece, counts)
            for key, item in self._load().items()
            for number, (piece, counts) in enumerate(zip(item["pieces"], item["counts"], strict=True), 1)
        ]
        if not pieces:
            return []
        average = sum(counts.total() for *_, counts in pieces) / len(pieces)
        scores = [0.0] * len(pieces)
        for word in set(words(query)):
            holders = sum(word in counts for *_, counts in pieces)
            weight = math.log(1 + (len(pieces) - holders + 0.5) / (holders + 0.5))
            for index, (*_, counts) in enumerate(pieces):
                if count := counts[word]:
                    scores[index] += weight * count * (K1 + 1) / (count + K1 * (1 - B + B * counts.total() / average))
        best = sorted((index for index, score in enumerate(scores) if score), key=lambda i: -scores[i])[:limit]
        found = []
        for index in best:
            key, number, name, piece, _ = pieces[index]
            title = f"{name}, p. {piece['page']}" if piece["page"] else name
            found.append(Source(f"library:{key}/{number}", title, None, piece["text"]))
        return found
