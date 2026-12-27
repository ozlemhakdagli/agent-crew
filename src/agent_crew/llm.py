"""Model client for any OpenAI-compatible server, with a hard call budget."""

from __future__ import annotations

import json
import re
import threading
from typing import Protocol

import httpx

from .messages import AppError
from .settings import Settings


class ServiceUnavailable(AppError):
    """The model or the search could not be reached. This is an outage, not a bad answer."""


class UnusableAnswer(AppError):
    """The model answered, but the answer is cut off or not in the expected form."""


class BudgetExceeded(AppError):
    """The run used all of its allowed model calls."""


class ChatModel(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class HttpChatModel:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self._settings = settings
        self._transport = transport
        self._effort = "" if settings.reasoning_effort == "default" else settings.reasoning_effort

    def _client(self, timeout: float) -> httpx.Client:
        key = self._settings.api_key
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        return httpx.Client(timeout=timeout, transport=self._transport, headers=headers)

    def available(self) -> bool:
        try:
            with self._client(3) as client:
                return client.get(f"{self._settings.base_url}/models").is_success
        except (httpx.HTTPError, httpx.InvalidURL):
            return False

    def complete(self, system: str, user: str) -> str:
        payload = {
            "temperature": 0.2,
            "max_tokens": self._settings.max_answer_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if self._settings.model:  # LM Studio uses the loaded model when no name is sent
            payload["model"] = self._settings.model
        try:
            with self._client(self._settings.timeout_seconds) as client:
                url = f"{self._settings.base_url}/chat/completions"
                effort = {"reasoning_effort": self._effort} if self._effort else {}
                response = client.post(url, json=payload | effort)
                if effort and response.status_code in (400, 422):  # not every server knows this field
                    response = client.post(url, json=payload)
                    if response.is_success:
                        self._effort = ""
                response.raise_for_status()
        except httpx.HTTPStatusError as error:
            detail = f"{error.response.status_code} {error.response.text[:200]}"
            raise ServiceUnavailable("model_http", detail=detail) from error
        except (httpx.ReadTimeout, httpx.WriteTimeout) as error:
            raise ServiceUnavailable("model_slow", seconds=f"{self._settings.timeout_seconds:g}") from error
        except (httpx.HTTPError, httpx.InvalidURL) as error:
            raise ServiceUnavailable("model_unreachable", url=self._settings.base_url) from error
        return _read_answer(response)


def _read_answer(response: httpx.Response) -> str:
    try:
        choice = response.json()["choices"][0]
        text, reason = choice["message"]["content"], choice.get("finish_reason")
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        raise UnusableAnswer("model_shape") from error
    if not isinstance(text, str):
        raise UnusableAnswer("model_shape")
    text = text.rpartition("</think>")[2]
    if reason == "length" or "<think>" in text:
        raise UnusableAnswer("model_cut")
    return text.strip()


class BudgetedModel:
    """Counts the calls of one run and stops at the limit."""

    def __init__(self, model: ChatModel, max_calls: int):
        self._model = model
        self._max_calls = max_calls
        self._lock = threading.Lock()
        self.calls = 0

    def complete(self, system: str, user: str) -> str:
        with self._lock:
            if self.calls >= self._max_calls:
                raise BudgetExceeded("budget", limit=self._max_calls)
            self.calls += 1
        return self._model.complete(system, user)


def parse_list(text: str) -> list:
    """Read the JSON list in an answer, even when the model wraps it in other text. A lone object counts as a list."""
    for pattern in (r"\[.*\]", r"\{.*\}"):
        if match := re.search(pattern, text, flags=re.DOTALL):
            try:
                found = json.loads(match.group(), strict=False)
            except json.JSONDecodeError:
                continue
            return found if isinstance(found, list) else [found]
    return []


def parse_objects(text: str) -> list[dict]:
    return [item for item in parse_list(text) if isinstance(item, dict)]


def parse_strings(text: str) -> list[str]:
    return [item.strip() for item in parse_list(text) if isinstance(item, str) and item.strip()]
