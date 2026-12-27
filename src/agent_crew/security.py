"""The app has no login. These rules make sure that only its own page, on this computer, can use it.

See docs/threat-model.md for what each rule is for.
"""

from __future__ import annotations

import json
from urllib.parse import urlsplit

from fastapi import FastAPI
from starlette.datastructures import Headers, MutableHeaders
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .messages import Message as Text

ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
MAX_BODY = 1_000_000
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cache-Control": "no-cache",
}


def _foreign(headers: Headers) -> bool:
    """Whether another website, or another program's page on this computer, sent the request."""
    if headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        return True
    origin = headers.get("origin")
    return origin is not None and urlsplit(origin).netloc != headers.get("host")


class Guard:
    """Refuses foreign requests and oversized bodies, and adds the security headers to every answer."""

    def __init__(self, app: ASGIApp, upload_path: str, max_upload: int) -> None:
        self._app = app
        self._upload_path = upload_path
        self._max_upload = max_upload

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        limit = self._max_upload if scope["path"] == self._upload_path else MAX_BODY
        size, too_large, started = 0, False, False

        async def answer(message: Message) -> None:
            nonlocal started
            if too_large and not started:
                started = True
                await _refuse(send, 413, "too_large")
            if too_large:
                return
            if message["type"] == "http.response.start":
                started = True
                found = MutableHeaders(scope=message)
                for name, value in HEADERS.items():
                    found[name] = value
            await send(message)

        async def counted() -> Message:
            nonlocal size, too_large
            message = await receive()
            size += len(message.get("body", b""))
            if size > limit:
                too_large = True
                return {"type": "http.disconnect"}
            return message

        if scope["path"].startswith("/api/") and _foreign(headers):
            await _refuse(send, 403, "not_allowed")
        elif headers.get("content-length", "0").isdigit() and int(headers.get("content-length", "0")) > limit:
            await _refuse(send, 413, "too_large")
        else:
            try:
                await self._app(scope, counted, answer)
            except Exception:
                if not too_large:
                    raise
            if too_large and not started:
                await _refuse(send, 413, "too_large")


async def _refuse(send: Send, status: int, key: str) -> None:
    body = json.dumps({"error": Text(key).both()}, ensure_ascii=False).encode()
    headers = {**HEADERS, "Content-Type": "application/json", "Content-Length": str(len(body))}
    raw = [(name.lower().encode(), value.encode()) for name, value in headers.items()]
    await send({"type": "http.response.start", "status": status, "headers": raw})
    await send({"type": "http.response.body", "body": body})


def secure(app: FastAPI, upload_path: str, max_upload: int) -> None:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)
    app.add_middleware(Guard, upload_path=upload_path, max_upload=max_upload)
