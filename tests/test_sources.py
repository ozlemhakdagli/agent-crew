import httpx
import pytest

from agent_crew.llm import ServiceUnavailable
from agent_crew.sources import search_openalex

WORK = {
    "id": "https://openalex.org/W1",
    "doi": "https://doi.org/10.1/x",
    "title": "Code review",
    "publication_year": 2024,
    "abstract_inverted_index": {"finds": [1], "Review": [0], "bugs": [2]},
}


def search(status: int = 200, body: object = None, seen: list | None = None, **options):
    def answer(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=body)

    return search_openalex("code review", transport=httpx.MockTransport(answer), **options)


def test_the_abstract_is_put_back_in_order_and_papers_without_one_are_left_out():
    seen = []
    found = search(body={"results": [WORK, {"id": "W2", "title": "No abstract"}]}, seen=seen, api_key="k")
    assert [(source.url, source.text) for source in found] == [("https://doi.org/10.1/x", "Review finds bugs")]
    assert seen[0].url.params["search"] == "code review" and seen[0].headers["Authorization"] == "Bearer k"


@pytest.mark.parametrize(("status", "body", "words"), [(429, {}, "limit"), (500, {}, "500"), (200, {}, "KeyError")])
def test_a_failed_search_explains_itself(status, body, words):
    with pytest.raises(ServiceUnavailable) as error:
        search(status, body)
    assert words in error.value.message.en
