"""Academic search on OpenAlex. Only the search query is sent there."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import httpx

from .llm import ServiceUnavailable

OPENALEX_URL = "https://api.openalex.org/works"
MAX_ABSTRACT_CHARS = 1800


@dataclass(frozen=True)
class Source:
    url: str
    title: str
    year: int | None
    text: str


def reference(source: dict) -> str:
    """A source as one line of a text. Only a web address is of use to other readers."""
    year = f" ({source['year']})" if source["year"] else ""
    address = f" {source['url']}" if source["url"].startswith("http") else ""
    return f"[{source['number']}] {source['title']}{year}.{address}"


SearchFunction = Callable[[str], list[Source]]


def _abstract(inverted_index: dict[str, list[int]] | None) -> str:
    """OpenAlex stores abstracts as word -> positions; put the words back in order."""
    positions = sorted((position, word) for word, places in (inverted_index or {}).items() for position in places)
    text = " ".join(word for _, word in positions)
    if len(text) <= MAX_ABSTRACT_CHARS:
        return text
    start = MAX_ABSTRACT_CHARS // 3
    return f"{text[:start]} … {text[start - MAX_ABSTRACT_CHARS :]}"  # the results and conclusions come last


def _read_works(works: list[dict]) -> list[Source]:
    sources = []
    for work in works:
        text = _abstract(work.get("abstract_inverted_index"))
        if text:  # a title alone cannot support a claim
            url = work.get("doi") or work["id"]
            sources.append(Source(url, work.get("title") or "(untitled)", work.get("publication_year"), text))
    return sources


def search_openalex(
    query: str, limit: int = 5, transport: httpx.BaseTransport | None = None, api_key: str = ""
) -> list[Source]:
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    # By meaning: the search by words wants every word of the query in the paper, so it misses the best known ones.
    params = {"search.semantic": query, "filter": "has_abstract:true", "per_page": limit}
    try:
        with httpx.Client(timeout=30, transport=transport) as client:
            response = client.get(OPENALEX_URL, params=params, headers=headers)
            response.raise_for_status()
            return _read_works(response.json()["results"])
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 429:
            raise ServiceUnavailable("search_limit") from error
        raise ServiceUnavailable("search_failed", detail=error.response.status_code) from error
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ServiceUnavailable("search_failed", detail=type(error).__name__) from error
