"""Settings from environment variables, with an optional .env file in the working folder."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from .messages import AppError


@dataclass(frozen=True)
class Settings:
    # Not "localhost": Windows tries IPv6 first and loses two seconds on every new connection.
    base_url: str = "http://127.0.0.1:1234/v1"
    model: str = ""
    api_key: str = field(default="", repr=False)  # keys never show up in logs
    openalex_api_key: str = field(default="", repr=False)
    timeout_seconds: float = 120.0
    max_answer_tokens: int = 4000  # small models can repeat themselves without end
    max_llm_calls: int = 30
    reasoning_effort: str = "none"  # small models can think in circles; "default" leaves it to the server
    data_dir: Path = Path("data")


def _read_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    values = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"'")
    return values


def load_settings(env_file: Path = Path(".env")) -> Settings:
    values = {**_read_env_file(env_file), **os.environ}
    defaults = Settings()

    def number(name: str, default, kind):
        try:
            value = kind(values.get(name) or default)
        except ValueError:
            value = 0
        if value <= 0:
            raise AppError("setting", name=name, value=values[name])
        return value

    base_url = (values.get("LLM_BASE_URL") or defaults.base_url).rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        raise AppError("setting_url", name="LLM_BASE_URL")
    return Settings(
        base_url=base_url,
        model=values.get("LLM_MODEL", defaults.model),
        api_key=values.get("LLM_API_KEY", defaults.api_key),
        openalex_api_key=values.get("OPENALEX_API_KEY", defaults.openalex_api_key),
        timeout_seconds=number("LLM_TIMEOUT_SECONDS", defaults.timeout_seconds, float),
        max_answer_tokens=number("MAX_ANSWER_TOKENS", defaults.max_answer_tokens, int),
        max_llm_calls=number("MAX_LLM_CALLS", defaults.max_llm_calls, int),
        reasoning_effort=values.get("LLM_REASONING_EFFORT") or defaults.reasoning_effort,
        data_dir=Path(values.get("DATA_DIR") or defaults.data_dir),
    )
