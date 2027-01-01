"""A message in a running chat builds on the answers before it: "turn this into a report"."""

from agent_crew.sources import Source

PAIR = Source("https://example.org/pair", "Pair programming", 2011, "Pairs made 15 percent fewer mistakes.")
REVIEW = Source("https://example.org/review", "Code review", 2014, "Reviews found 60 percent of the mistakes.")


def papers(page, answer="İncelemeler hataların yüzde 60'ını buldu [2]."):
    page.found = [PAIR, REVIEW]
    page.model.answers["Do the task from the sources"] = answer
    return page.chat("Kod incelemesi işe yarıyor mu?", ("spyglass", "Bul"))["id"]


def follow_up(page, chat, text, *plan):
    return page.chat(text, *plan, chat=chat)["messages"][-1]


def test_a_text_made_from_the_last_answer_keeps_its_sources(page):
    chat = papers(page)
    page.model.answers["Write the requested text"] = "# Not\n\nİncelemeler hataların yüzde 60'ını buldu [2]."
    reply = follow_up(page, chat, "Bunu nota çevir", ("quill", "Yaz"))
    assert reply["warnings"] == []
    assert [(item["number"], item["title"]) for item in reply["sources"]] == [(2, "Code review")]


def test_an_answer_that_names_no_earlier_source_lists_none(page):
    reply = follow_up(page, papers(page), "Teşekkürler")
    assert reply["text"] == "Merhaba!" and reply["sources"] == []


def test_a_paper_that_is_found_again_keeps_its_number(page):
    chat = papers(page)
    page.found = [REVIEW]
    reply = follow_up(page, chat, "Başka kanıt var mı?", ("spyglass", "Bul"))
    assert "[2] Code review (2014)\nReviews found" in page.model.asked("Do the task from the sources")[-1]
    assert [item["number"] for item in reply["sources"]] == [2]


def test_answers_that_number_their_sources_differently_do_not_mix(page):
    """Up to 0.4.0 every answer of a chat began again with [1]."""

    def old(text, source):
        known = {"number": 1, "url": source.url, "title": source.title, "year": source.year}
        return {"role": "crew", "at": "2026-12-31T10:00:00", "text": text, "sources": [known], "warnings": []}

    chat = papers(page)
    messages = [old("Eşli çalışmak işe yaradı [1].", PAIR), old("İnceleme işe yaradı [1].", REVIEW)]
    page.app.state.services.store.update("chat", chat, messages=messages)
    follow_up(page, chat, "Özetle")
    said = page.model.asked("Answer the user directly")[-1]
    assert "İnceleme işe yaradı [1]." in said and "Eşli çalışmak işe yaradı [2]." in said


def test_the_writer_sees_the_whole_last_answer(page):
    chat = papers(page, "Uzun bir bulgu. " * 150 + "Ama bir çalışma tersini buldu [1].")
    follow_up(page, chat, "Bunu nota çevir", ("quill", "Yaz"))
    assert "tersini buldu [1]" in page.model.asked("Write the requested text")[-1]


def test_old_messages_make_room_for_the_newest(page):
    chat = papers(page, "a" * 4000 + " eski son [1]")
    page.model.answers["Do the task from the sources"] = "b" * 3000 + " yeni son [2]"
    follow_up(page, chat, "Devam et", ("spyglass", "Bul"))
    follow_up(page, chat, "Özetle")
    said = page.model.asked("Answer the user directly")[-1]
    assert "yeni son" in said and "eski son" not in said and len(said) < 8000


def test_an_unsupported_number_does_not_become_a_fact_by_being_repeated(page):
    chat = papers(page, "İncelemeler 4711 hata buldu [2].")
    page.model.answers["Write the requested text"] = "# Not\n\nİncelemeler 4711 hata buldu [2]."
    reply = follow_up(page, chat, "Bunu nota çevir", ("quill", "Yaz"))
    assert "4711" in reply["warnings"][0]["tr"]


def test_an_error_in_the_chat_does_not_stop_the_next_message(page):
    page.model.answers["Answer the user directly"] = ["", "Merhaba!"]
    chat = page.chat("Selam")
    assert chat["messages"][1]["error"] and follow_up(page, chat["id"], "Selam")["text"] == "Merhaba!"


def test_a_source_number_that_never_existed_is_not_passed_on(page):
    chat = papers(page, "İncelemeler işe yaradı [2, 9]. Herkes memnun [7].")
    follow_up(page, chat, "Özetle")
    said = page.model.asked("Answer the user directly")[-1]
    assert "işe yaradı [2]. Herkes memnun." in said
