import json
import re
import sqlite3
from io import BytesIO

import pytest
from conftest import Page
from docx import Document
from langsmith.utils import get_env_var, tracing_is_enabled

from agent_crew.crew import CREW, find_agent
from agent_crew.export import minutes_file


def test_coordinator_answers_small_talk_alone(page):
    chat = page.chat("Selam")
    assert [m["text"] for m in chat["messages"]] == ["Selam", "Merhaba!"]
    assert chat["messages"][1]["agents"] == ["compass"] and not chat["busy"]


def test_researcher_answers_with_a_source_and_every_step_is_kept(page):
    reply = page.chat("Damla sulama su tasarrufu sağlar mı?", ("spyglass", "Kanıt bul"))["messages"][1]
    assert reply["sources"][0]["title"] == "Drip irrigation" and reply["warnings"] == []
    run = page.wait()
    assert [step["agent"] for step in run["steps"]] == ["compass", "spyglass", "lens", "seal"]
    assert run["steps"][0]["sent"] == ["spyglass"] and {step["state"] for step in run["steps"]} == {"done"}


def test_reviewer_sends_the_work_back_only_once(page):
    page.model.answers["Check the work against"] = '{"verdict": "redo", "note": "Yılı yaz."}'
    page.chat("Kanıt?", ("spyglass", "Bul"))
    assert [s["agent"] for s in page.wait()["steps"]] == ["compass", "spyglass", "lens", "spyglass", "seal"]


def test_redo_replaces_the_first_draft_and_its_proposal(page):
    page.model.answers["Check the work against"] = '{"verdict": "redo", "note": "Kısalt."}'
    page.model.answers["Write the requested text"] = ["# İlk", "# İkinci"]
    page.chat("Duyuru yaz", ("quill", "Yaz"))
    assert [item["title"] for item in page.call("GET", "/approvals")] == ["İkinci"]
    assert "Kısalt." in page.model.asked("Write the requested text")[1]


def test_later_agents_see_earlier_work_and_the_coordinator_combines(page):
    reply = page.chat("Araştır ve planla", ("spyglass", "Bul"), ("almanac", "Planla"))["messages"][1]
    assert reply["text"] == "Birleşik cevap [1]." and len(reply["approvals"]) == 2
    assert "yüzde 32" in page.model.asked("Break the work into")[0]


def test_unknown_repeated_and_inactive_agents_are_left_out_of_the_plan(page):
    page.call("PUT", "/crew/quill", active=False, note="")
    page.chat("5 x 3", ("ghost", "a"), ("quill", "b"), ("divider", "c"), ("divider", "d"))
    assert page.wait()["steps"][0]["sent"] == ["divider"]
    assert "quill" not in next(system for system, _ in page.model.seen if "Decide who" in system)


def test_numbers_come_from_code(page):
    reply = page.chat("3 tane 1250,50 TL", ("divider", "Hesapla"))["messages"][1]
    assert "3.751,5" in reply["text"] and reply["warnings"] == []


def test_archivist_says_so_when_nothing_is_there(page):
    reply = page.chat("Belgemde ne var?", ("logbook", "Bak"))["messages"][1]
    assert "bir şey yok" in reply["text"] and not page.model.asked("Do the task.")


def test_archivist_reads_documents_and_memory(page):
    page.client.post("/api/library?name=not.txt", content="Seranın alanı 240 metrekare.".encode())
    page.call("POST", "/memory", 201, text="Bütçe 900 TL")
    reply = page.chat("Sera alanı nedir?", ("logbook", "Bak"))["messages"][1]
    assert reply["sources"][0]["title"] == "not.txt" and "Bütçe 900 TL" in page.model.asked("Do the task.")[0]


def test_a_failed_search_is_reported_not_hidden(page):
    page.found = []
    assert "bulunamadı" in page.chat("x", ("spyglass", "y"))["messages"][1]["text"]


def test_a_model_error_is_shown_in_the_chat(page):
    page.model.answers["Answer the user directly"] = ""
    chat = page.chat("Selam")
    assert chat["messages"][1]["error"]["tr"] == "Model boş cevap verdi." and page.wait()["state"] == "failed"


def test_the_users_note_reaches_only_that_agent(page):
    page.call("PUT", "/crew/quill", active=True, note="Resmî yaz.")
    page.chat("Duyuru", ("quill", "Yaz"))
    assert [("Resmî yaz." in system) for system, _ in page.model.seen] == [False, True, False]


def test_nothing_is_created_before_the_user_says_yes(page):
    page.chat("Planla", ("almanac", "Planla"))
    assert page.call("GET", "/tasks") == []
    first, second = page.call("GET", "/approvals")
    page.call("POST", f"/approvals/{first['id']}", accept=True, title="Yeni ad")
    page.call("POST", f"/approvals/{second['id']}", accept=False)
    assert [task["title"] for task in page.call("GET", "/tasks")] == ["Yeni ad"]
    page.call("POST", f"/approvals/{first['id']}", 422, accept=True)
    assert len(page.call("GET", "/tasks")) == 1


def test_an_approved_draft_becomes_a_searchable_document(page):
    page.chat("Duyuru", ("quill", "Yaz"))
    page.call("POST", f"/approvals/{page.call('GET', '/approvals')[0]['id']}", accept=True)
    document = page.call("GET", "/library")[0]
    assert document["name"] == "Duyuru.md" and page.call("GET", f"/library/{document['id']}")["text"].startswith(
        "# Duyuru"
    )
    word = page.call("GET", f"/library/{document['id']}/docx")
    assert Document(BytesIO(word.content)).paragraphs[0].text == "Duyuru"


def hold_meeting(page, **body):
    sent = page.call("POST", "/meetings", 202, language="tr", **body)
    page.wait()
    return page.call("GET", f"/meetings/{sent['meeting']}")


def test_a_meeting_goes_through_all_stages(page):
    meeting = hold_meeting(page, topic="Su", members=["lens", "spyglass", "divider"])
    assert meeting["state"] == "done" and meeting["agenda"] == ["Su tasarrufu", "Bütçe"]
    assert [line["agent"] for line in meeting["lines"]] == ["spyglass", "divider", "lens"]
    assert [(job["agent"], bool(job["result"])) for job in meeting["jobs"]] == [("spyglass", True)]
    assert meeting["summary"] == "- Makale bulundu." and len(meeting["sources"]) == 1
    text = "\n".join(
        p.text for p in Document(BytesIO(page.call("GET", f"/meetings/{meeting['id']}/docx").content)).paragraphs
    )
    assert "Değerlendirici: En zayıf nokta ölçüm." in text and "Drip irrigation" in text


def test_the_minutes_name_a_document_of_the_user_without_an_address(page):
    page.client.post("/api/library?name=plan.txt", content=b"Sulama belgesi.")
    meeting = hold_meeting(page, topic="Sulama belgesi", members=["logbook", "lens"])
    minutes = page.call("GET", f"/meetings/{meeting['id']}/docx").content
    assert "[1] plan.txt." in [paragraph.text for paragraph in Document(BytesIO(minutes)).paragraphs]


def test_a_decision_is_remembered_and_reaches_the_next_meeting(page):
    hold_meeting(page, topic="Su")
    item = page.call("GET", "/approvals")[0]
    assert item["kind"] == "decision" and page.call("GET", "/meetings")[0]["waiting"] == 1
    page.call("POST", f"/approvals/{item['id']}", accept=False)
    hold_meeting(page)
    assert "Karar: Bütçe artırılsın mı? Reddedildi." in page.model.asked("You open a crew meeting")[1]


def test_the_user_can_speak_during_a_meeting_and_stop_it(page):
    page.model.gate.clear()
    sent = page.call("POST", "/meetings", 202, topic="Su", language="tr")
    page.call("POST", f"/meetings/{sent['meeting']}/notes", 201, text="Bütçe 900 TL")
    page.call("DELETE", f"/meetings/{sent['meeting']}", 422)
    page.call("POST", f"/runs/{sent['run']}/stop", 204)
    page.model.gate.set()
    assert page.wait()["state"] == "stopped"
    meeting = page.call("GET", f"/meetings/{sent['meeting']}")
    assert meeting["state"] == "stopped" and meeting["lines"][0] == {"agent": "user", "text": "Bütçe 900 TL"}
    page.call("POST", f"/meetings/{sent['meeting']}/notes", 422, text="geç")
    page.call("DELETE", f"/meetings/{sent['meeting']}", 204)


def test_a_meeting_needs_two_agents(page):
    page.call("POST", "/meetings", 422, members=["lens"])


def test_an_agent_does_its_task(page):
    task = page.call("POST", "/tasks", 201, title="Makale bul", owner="spyglass")
    page.call("POST", f"/tasks/{task['id']}/run", 202, language="tr")
    page.wait()
    task = page.call("GET", "/tasks")[0]
    assert task["state"] == "done" and "[1]" in task["result"]["text"] and task["result"]["sources"]
    mine = page.call("POST", "/tasks", 201, title="Ara", owner="me")
    page.call("POST", f"/tasks/{mine['id']}/run", 422)


def test_a_failed_task_stays_open(page):
    page.model.answers["Write one English search query"] = ""
    task = page.call("POST", "/tasks", 201, title="Makale bul", owner="spyglass")
    page.call("POST", f"/tasks/{task['id']}/run", 202, language="tr")
    page.wait()
    task = page.call("GET", "/tasks")[0]
    assert task["state"] == "open" and task["result"]["error"]["en"] == "The model gave an empty answer."


def test_focus_only_holds_real_tasks(page):
    page.call("POST", "/focus", 422, language="tr")
    page.call("POST", "/tasks", 201, title="Uzak", due="2030-01-01")
    near = page.call("POST", "/tasks", 201, title="Yakın", due="2026-01-01")
    page.call("POST", "/focus", 202, language="tr")
    page.wait()
    today = page.call("GET", "/today")
    assert today["focus"] == [{"task": near["id"], "why": "tarihi yakın"}] and today["steps"] == 1


def test_live_events_tell_who_works(page):
    last = page.call("GET", "/activity")["last"]
    page.chat("2 + 3", ("divider", "Hesapla"))
    events = page.call("GET", f"/activity?after={last}&wait=1")["events"]
    steps = [(e["agent"], e["state"]) for e in events if e["type"] == "step"]
    assert ("divider", "running") in steps and ("divider", "done") in steps
    assert [e["state"] for e in events if e["type"] == "run"] == ["queued", "running", "done"]


def test_crew_shows_the_work_of_the_week(page):
    page.chat("2 + 3", ("divider", "Hesapla"))
    agents = {agent["id"]: agent for agent in page.call("GET", "/crew")["agents"]}
    assert agents["divider"]["today"] == 1 and agents["divider"]["week"][-1] == 1 and agents["quill"]["last"] is None
    assert "brief" not in agents["divider"]
    page.call("PUT", "/crew/seal", 422, active=False, note="")
    page.call("PUT", "/crew/ghost", 404, active=True, note="")


def test_the_end_of_the_app_closes_the_database(page):
    with page.client:  # the app begins and ends as it does under the server
        page.chat("Selam")
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        page.app.state.services.store.all("chat")


def test_work_cut_by_a_restart_says_so(store, tmp_path):
    chat = store.add("chat", title="x", updated="", messages=[{"role": "user", "text": "x", "at": ""}])
    for subject in (chat["id"], "a deleted chat"):
        store.add("run", kind="chat", subject=subject, title="x", state="running", steps=[], error=None)
    meeting = store.add("meeting", title="x", state="running", error=None)
    earlier = {"text": "Eski sonuç", "warnings": []}
    store.add("task", title="x", due="", owner="quill", state="running", result=earlier)
    page = Page(tmp_path)
    client = page.client

    assert {run["state"] for run in client.get("/api/runs").json()} == {"failed"}
    assert "yarıda kaldı" in client.get(f"/api/chats/{chat['id']}").json()["messages"][-1]["error"]["tr"]
    cut = client.get(f"/api/meetings/{meeting['id']}").json()
    assert cut["state"] == "failed" and "yarıda kaldı" in cut["error"]["tr"]
    task = client.get("/api/tasks").json()[0]
    assert task["state"] == "open" and task["result"]["text"] == "Eski sonuç"
    assert "yarıda kaldı" in task["result"]["error"]["tr"]
    page.app.state.services.close()


@pytest.mark.parametrize("kind", ["chats", "meetings", "tasks", "library", "memory"])
def test_deleting_answers_with_nothing(page, kind):
    page.call("DELETE", f"/{kind}/{'a' * 32}", 404)
    note = page.call("POST", "/memory", 201, text="x")
    response = page.call("DELETE", f"/memory/{note['id']}", 204)
    assert response.content == b"" and "json" not in response.headers.get("content-type", "")


def test_other_sites_cannot_use_the_app(page):
    assert page.client.get("/api/tasks", headers={"sec-fetch-site": "cross-site"}).status_code == 403
    assert page.client.get("/api/tasks", headers={"host": "evil.example"}).status_code == 400


def test_the_writer_works_last_whatever_the_plan_says(page):
    page.chat("x", ("quill", "Yaz"), ("spyglass", "Bul"))
    assert page.wait()["steps"][0]["sent"] == ["spyglass", "quill"]


def test_the_coordinator_knows_the_crew_and_the_open_work(page):
    page.call("POST", "/tasks", 201, title="Vana al")
    page.chat("Ekipte kim var?")
    asked = page.model.asked("Answer the user directly")[0]
    assert "- Denetçi:" in asked and "Vana al" in asked


def test_marks_around_the_material_never_reach_the_page(page):
    page.model.answers["Answer the user directly"] = "<data>Merhaba</data> dünya"
    assert page.chat("Selam")["messages"][1]["text"] == "Merhaba dünya"


def test_a_meeting_starts_from_the_users_documents(page):
    page.client.post("/api/library?name=not.txt", content="Su tasarrufu hedefi yüzde 25.".encode())
    meeting = hold_meeting(page, topic="Su tasarrufu", members=["divider", "lens"])
    assert meeting["sources"][0]["title"] == "not.txt"
    assert "yüzde 25" in page.model.asked("Your job in the crew")[0]


def test_only_work_written_from_sources_has_to_name_them(page):
    page.client.post("/api/library?name=not.txt", content="Su tasarrufu hedefi yüzde 25.".encode())
    page.model.answers["Give out the work"] = '[{"agent": "divider", "task": "Hesapla", "why": "x"}]'
    assert hold_meeting(page, topic="Su tasarrufu 1250,5")["jobs"][0]["warnings"] == []


def test_no_sum_without_a_number(page):
    page.chat("Taşınmayı planla", ("divider", "Hesapla"), ("almanac", "Planla"))
    assert page.wait()["steps"][0]["sent"] == ["almanac"]


def test_agents_are_known_by_id_and_by_name(page):
    page.model.answers["Give out the work"] = '[{"agent": "Dürbün (Araştırmacı)", "task": "Makale bul"}]'
    assert [job["agent"] for job in hold_meeting(page, topic="Su")["jobs"]] == ["spyglass"]
    page.chat("Duyuru", ("KALEM", "Yaz"))
    assert page.wait()["steps"][0]["sent"] == ["quill"]


def test_the_summary_keeps_only_the_points(page):
    page.model.answers["Close the meeting"] = "Tamamdır.\n\n* Bir\n* İki\n\nToplantı bitti."
    assert hold_meeting(page, topic="Su")["summary"] == "* Bir\n* İki"


def test_made_up_amounts_in_a_sum_are_flagged(page):
    page.model.answers["Set up the sums"] = '[{"label": "Tente", "expression": "2 * 5000", "unit": "TL"}]'
    warnings = page.chat("2 tente kaça gelir?", ("divider", "Hesapla"))["messages"][1]["warnings"]
    assert "5000" in warnings[0]["tr"]


def test_a_percentage_may_be_written_as_a_fraction(page):
    page.model.answers["Set up the sums"] = '[{"label": "Pay", "expression": "850000 * 0.20", "unit": "TL"}]'
    reply = page.chat("850.000 TL'nin yüzde 20'si", ("divider", "Hesapla"))["messages"][1]
    assert "170.000" in reply["text"] and reply["warnings"] == []


def test_a_percentage_as_the_answer_needs_no_support_for_the_hundred(page):
    page.model.answers["Set up the sums"] = '[{"label": "Pay", "expression": "30 / 240 * 100", "unit": "%"}]'
    reply = page.chat("30, 240'ın yüzde kaçı?", ("divider", "Hesapla"))["messages"][1]
    assert "12,5" in reply["text"] and reply["warnings"] == []


@pytest.mark.parametrize(
    ("expression", "unit", "shown"),
    [
        ("30 / 240", "%", "(30 / 240) * 100 = **12,5** %"),
        ("30 / 240", "yüzde", "(30 / 240) * 100 = **12,5** yüzde"),
        ("30 / 240 * 100", "percent", "30 / 240 * 100 = **12,5** percent"),
        ("30 / 240", "TL", "30 / 240 = **0,12** TL"),
        ("(30 + 240) / 2", "%", "(30 + 240) / 2 = **135** %"),  # the average of two percentages
        ("2 / 240 * 100", "%", ": 2 / 240 * 100 = **0,83** %"),  # a percentage already, though below one
        ("100.0 * 2 / 240", "%", ": 100.0 * 2 / 240 = **0,83** %"),
    ],
)
def test_a_share_is_turned_into_a_percentage_by_code(page, expression, unit, shown):
    page.model.answers["Set up the sums"] = json.dumps([{"label": "Pay", "expression": expression, "unit": unit}])
    reply = page.chat("30, 240'ın yüzde kaçı?", ("divider", "Hesapla"))["messages"][1]
    assert shown in reply["text"] and reply["warnings"] == []


def test_a_part_of_a_hundred_is_turned_into_a_percentage(page):
    page.model.answers["Set up the sums"] = '[{"label": "Pay", "expression": "30 / 100", "unit": "%"}]'
    reply = page.chat("100 kişiden 30'u yüzde kaç eder?", ("divider", "Hesapla"))["messages"][1]
    assert "= **30** %" in reply["text"] and reply["warnings"] == []


def test_a_made_up_hundred_is_flagged_when_it_is_an_amount(page):
    page.model.answers["Set up the sums"] = '[{"label": "Pay", "expression": "100 / 4", "unit": "TL"}]'
    reply = page.chat("Tente parasını 4 kişi bölüşürse ne düşer?", ("divider", "Hesapla"))["messages"][1]
    assert "100" in reply["warnings"][0]["tr"]


def test_the_analyst_takes_missing_numbers_from_the_documents(page):
    page.client.post("/api/library?name=not.txt", content="Sera 240 metrekare, bahçe 960 metrekare.".encode())
    page.model.answers["Set up the sums"] = ["[]", '[{"label": "Oran", "expression": "960 / 240", "unit": "kat"}]']
    page.model.answers["Write search words"] = "sera bahçe greenhouse garden"
    reply = page.chat("Bahçe seranın kaç katı?", ("divider", "Hesapla"))["messages"][1]  # no number in the request
    assert "= **4** kat" in reply["text"] and reply["warnings"] == []
    assert [source["title"] for source in reply["sources"]] == ["not.txt"]
    first, second = page.model.asked("Set up the sums")
    assert "240 metrekare" not in first and "240 metrekare" in second


def test_a_sum_from_the_documents_is_put_into_words_with_its_source(page):
    page.client.post("/api/library?name=not.txt", content="Sera 240 metrekare, bahçe 960 metrekare.".encode())
    page.model.answers["Set up the sums"] = ["[]", '[{"label": "Oran", "expression": "960 / 240", "unit": "kat"}]']
    page.model.answers["Write search words"] = "sera bahçe greenhouse garden"
    page.model.answers["Do the task."] = "Bahçe 960 metrekaredir [1]. Seranın 4 katıdır [Worked out by code]."
    reply = page.chat("Bahçe seranın kaç katı?", ("divider", "Hesapla"))["messages"][1]
    assert reply["text"] == "Bahçe 960 metrekaredir [1]. Seranın 4 katıdır.\n\n- Oran: 960 / 240 = **4** kat"
    [material] = page.model.asked("Do the task.")
    assert "240 metrekare" in material and "960 / 240 = **4** kat" in material


@pytest.mark.parametrize("words", ["Bahçe seranın 14 katıdır [1].", "Bahçe 960 metrekaredir [1].", "Oran var [4]."])
def test_words_that_do_not_agree_with_the_sum_are_left_out(page, words):
    page.client.post("/api/library?name=not.txt", content="Sera 240 metrekare, bahçe 960 metrekare.".encode())
    page.model.answers["Set up the sums"] = ["[]", '[{"label": "Oran", "expression": "960 / 240", "unit": "kat"}]']
    page.model.answers["Write search words"] = "sera bahçe greenhouse garden"
    page.model.answers["Do the task."] = words
    reply = page.chat("Bahçe seranın kaç katı?", ("divider", "Hesapla"))["messages"][1]
    assert reply["text"] == "- Oran: 960 / 240 = **4** kat" and reply["warnings"] == []


def test_made_up_amounts_are_replaced_by_those_in_the_documents(page):
    page.client.post("/api/library?name=not.txt", content=b"Bir tente 4200 TL.")
    page.model.answers["Set up the sums"] = [
        '[{"label": "Tente", "expression": "2 * 5000", "unit": "TL"}]',
        '[{"label": "Tente", "expression": "2 * 4200", "unit": "TL"}]',
    ]
    page.model.answers["Write search words"] = "tente awning"
    reply = page.chat("2 tente kaça gelir?", ("divider", "Hesapla"))["messages"][1]
    assert "8.400" in reply["text"] and reply["warnings"] == []


def test_what_needs_no_sum_is_answered_from_the_documents(page):
    page.client.post("/api/library?name=not.txt", content=b"Bir tente ve iki masa var.")
    page.model.answers["Set up the sums"] = ['[{"label": "Tente", "expression": "2 * 5000", "unit": "TL"}]', "[]"]
    page.model.answers["Write search words"] = "tente awning"
    reply = page.chat("2 tente kaça gelir?", ("divider", "Hesapla"))["messages"][1]
    assert reply["text"] == "Belgede böyle yazıyor [1]."  # and not the made-up 2 * 5000
    assert reply["warnings"] == [] and len(page.model.asked("Write search words")) == 1


def test_made_up_dates_are_replaced_by_those_in_the_documents(page):
    page.client.post("/api/library?name=not.txt", content="Açılış 9 Mayıs 2027, kapanış 7 Haziran 2027.".encode())
    made_up, right = (
        json.dumps([{"label": "Süre", "expression": expression, "unit": "gün"}])
        for expression in ("2027-05-04 - 2027-05-01", "2027-06-07 - 2027-05-09")
    )
    page.model.answers["Set up the sums"] = [made_up, right]
    page.model.answers["Write search words"] = "açılış kapanış opening closing"
    reply = page.chat("2027'de açılıştan kapanışa kaç gün var?", ("divider", "Hesapla"))["messages"][1]
    assert "**29** gün" in reply["text"] and reply["warnings"] == []


@pytest.mark.parametrize(
    ("words", "shown"),
    [("Son gün 19 Mayıs 2027 [1].", "Son gün 19 Mayıs 2027 [1].\n\n"), ("Son gün 15 Mayıs [1].", "")],
)
def test_a_date_before_one_in_the_documents_is_found_by_code(page, words, shown):
    page.client.post("/api/library?name=not.txt", content="Eski sürüm 30 Haziran 2027'de kapanıyor.".encode())
    sums = [{"label": "Son gün", "expression": "2027-06-30 - 6 hafta", "unit": "tarih"}]
    page.model.answers["Set up the sums"] = ["[]", json.dumps(sums)]
    page.model.answers["Write search words"] = "eski sürüm old version"
    page.model.answers["Do the task."] = words
    reply = page.chat("Eski sürüm kapanmadan 6 hafta önce hangi gün?", ("divider", "Hesapla"))["messages"][1]
    assert reply["text"] == f"{shown}- Son gün: 2027-06-30 - 6 hafta = **2027-05-19 (Çarşamba)**"
    assert reply["warnings"] == []


@pytest.mark.parametrize(
    ("request_text", "expression", "unit", "shown"),
    [
        (
            "Faiz %3,125'ten %3,875'e çıktı, kaç puan arttı?",
            "(3.875 - 3.125) * 100",
            "puan",
            "3.875 - 3.125 = **0,75** puan",
        ),
        ("Oran 0,3'ten 0,5'e çıktı, kaç puan?", "(0.5 - 0.3) * 100", "puan", "(0.5 - 0.3) * 100 = **20** puan"),
        ("Kutu 3 liradan 5 liraya çıktı, 100 kutuda fark ne?", "(5 - 3) * 100", "TL", "(5 - 3) * 100 = **200** TL"),
    ],
)
def test_the_points_between_two_percentages_are_not_multiplied_again(page, request_text, expression, unit, shown):
    page.model.answers["Set up the sums"] = json.dumps([{"label": "Fark", "expression": expression, "unit": unit}])
    reply = page.chat(request_text, ("divider", "Hesapla"))["messages"][1]
    assert reply["text"] == f"- Fark: {shown}"


def test_the_documents_are_left_alone_when_the_request_has_the_numbers(page):
    page.client.post("/api/library?name=not.txt", content=b"Bir tente 4200 TL.")
    page.model.answers["Set up the sums"] = '[{"label": "Tente", "expression": "2 * 5000", "unit": "TL"}]'
    reply = page.chat("Tanesi 5000 TL'den 2 tente?", ("divider", "Hesapla"))["messages"][1]
    assert reply["sources"] == [] and page.model.asked("Write search words") == []


@pytest.mark.parametrize(
    ("request_text", "expression", "shown"),
    [
        ("Aylık 1.850 TL yılda ne tutar?", "1.850 * 12", "1850 * 12 = **22.200** TL"),
        ("Litresi 43,275 TL, 40 litre ne tutar?", "43.275 * 40", "43.275 * 40 = **1.731** TL"),
        ("2 litre, 0,125 litrelik kaç bardak eder?", "2 / 0.125", "2 / 0.125 = **16** TL"),
        ("1.500 TL'ye yüzde 20 KDV eklenirse?", "1500 * 1.20", "1500 * 1.20 = **1.800** TL"),
        ("12.400 TL'ye yüzde 18 indirim?", "12400 * 0.82", "12400 * 0.82 = **10.168** TL"),
        ("08.15'ten 17.00'ye kaç saat?", "17.00 - 8.15", "17:00 - 8:15 = **8,75** saat"),
        ("22:30'dan 01:45'e, 15 dakika molayla?", "01:45 - 22:30 - 15 / 60", "01:45 - 22:30 - 15 / 60 = **3** saat"),
    ],
)
def test_everyday_sums_are_right_and_raise_no_warning(page, request_text, expression, shown):
    sums = [{"label": "x", "expression": expression, "unit": shown.split()[-1]}]
    page.model.answers["Set up the sums"] = json.dumps(sums)
    reply = page.chat(request_text, ("divider", "Hesapla"))["messages"][1]
    assert shown in reply["text"] and reply["warnings"] == []


def test_the_months_of_a_year_need_no_support(page):
    page.client.post("/api/library?name=not.txt", content=b"Bir tente 4200 TL.")
    page.model.answers["Set up the sums"] = '[{"label": "Yıllık", "expression": "1850 * 12", "unit": "TL"}]'
    reply = page.chat("Aylık 1.850 TL yılda ne tutar?", ("divider", "Hesapla"))["messages"][1]
    assert "22.200" in reply["text"]
    assert (reply["warnings"], reply["sources"]) == ([], [])


def test_a_lone_number_is_not_a_sum(page):
    page.model.answers["Set up the sums"] = '[{"label": "Tente", "expression": "5000", "unit": "TL"}]'
    assert "kuramadım" in page.chat("2 tente kaça gelir?", ("divider", "Hesapla"))["messages"][1]["text"]


def test_the_writer_knows_the_documents_and_the_memory(page):
    page.client.post("/api/library?name=not.txt", content="Şenlik bahçede yapılacak.".encode())
    page.call("POST", "/memory", 201, text="Şenlik 14 Mart 2027")
    page.chat("Şenlik daveti yaz", ("quill", "Yaz"))
    material = page.model.asked("Write the requested text")[0]
    assert "bahçede" in material and "14 Mart 2027" in material


def test_the_same_proposal_waits_only_once(page):
    for _ in range(2):
        page.chat("Planla", ("almanac", "Planla"))
    assert len(page.call("GET", "/approvals")) == 2


def test_a_reason_that_only_repeats_the_task_is_dropped(page):
    page.call("POST", "/tasks", 201, title="Vana al")
    page.model.answers["Choose at most 3 tasks"] = '[{"number": 1, "why": "Vana al."}]'
    page.call("POST", "/focus", 202, language="tr")
    page.wait()
    assert page.call("GET", "/today")["focus"][0]["why"] == ""


NAUTICAL = [
    "Pusula",
    "Dürbün",
    "Defter",
    "Kalem",
    "Ajanda",
    "Pergel",
    "Mercek",
    "Mühür",
    "Compass",
    "Spyglass",
    "Logbook",
    "Quill",
    "Almanac",
    "Lens",
    "Seal",
]


def test_plain_names_are_job_titles_and_every_scene_has_its_own(page):
    script = page.client.get("/theme.js").text
    themes = set(json.loads(re.search(r"THEMES = (\[.*?\])", script)[1]))
    assert len(themes) == 10
    for agent in page.call("GET", "/crew")["agents"]:
        assert not set(agent["name"].values()) & set(NAUTICAL)
        assert set(agent["names"]) == themes - {"corporate", "modern"} and all(agent["task"].values())
    for language in ("tr", "en"):
        names = [name[language] for agent in CREW.values() for name in agent.names.values()]
        assert len(set(names)) == len(names) == 64


def test_every_name_of_an_agent_leads_to_the_same_agent():
    for agent in CREW.values():
        for name in (agent.id, *agent.name.values(), *(n for theme in agent.names.values() for n in theme.values())):
            assert find_agent(name) == agent.id, name


def test_the_model_and_the_word_file_use_job_titles(page):
    page.call("POST", "/tasks", 201, title="Vana al")
    page.chat("Planla", ("almanac", "Planla"))
    seen = " ".join(system + user for system, user in page.model.seen)
    assert not [name for name in NAUTICAL if f"{name}:" in seen or f"- {name}" in seen]


def test_the_minutes_name_the_agents_by_job_title():
    lines = [{"agent": "spyglass", "text": "Makale var."}, {"agent": "user", "text": "Tamam."}]
    meeting = {
        "language": "tr",
        "title": "A",
        "created": "2027-01-01T10:00",
        "summary": "",
        "agenda": [],
        "lines": lines,
    }
    document = Document(BytesIO(minutes_file({**meeting, "jobs": [], "sources": []})))
    assert "Araştırmacı: Makale var." in [paragraph.text for paragraph in document.paragraphs]


def test_the_coordinator_knows_which_documents_there_are(page):
    page.client.post("/api/library?name=festival-notes.txt", content=b"The garden holds 120 people.")
    page.chat("How many people does the garden hold?")
    assert "festival-notes.txt" in next(system for system, _ in page.model.seen if "Decide who" in system)


def test_a_warning_names_the_agent_in_both_languages(page):
    error = page.call("PUT", "/crew/compass", 422, active=False)["error"]
    assert error["tr"].startswith("Koordinatör")
    assert error["en"].startswith("Coordinator")


def test_the_coordinator_keeps_questions_about_the_users_tasks(page):
    page.client.post("/api/library?name=notes.txt", content=b"The garden holds 120 people.")
    page.chat("Bugün hangi işlerim var?")
    plan = next(system for system, _ in page.model.seen if "Decide who should handle" in system)
    assert "You see the user's task list yourself" in plan
    assert "never about the user's tasks" in plan


def test_the_crew_admits_that_it_cannot_see_the_news(page):
    page.chat("Bugünkü haberleri özetle")
    plan = next(system for system, _ in page.model.seen if "Decide who should handle" in system)
    reply = next(system for system, _ in page.model.seen if "Answer the user directly" in system)
    assert "not for news" in plan and "nobody in the crew can look up" in plan
    assert "Never guess it" in reply


def test_numbers_in_the_coordinators_own_answer_are_checked_too(page):
    page.model.answers["Answer the user directly"] = "Dolar bugün 57,40 TL."
    assert "57,40" in page.chat("Dolar kaç TL?")["messages"][1]["warnings"][0]["tr"]


def test_what_the_reviewer_wants_reaches_the_agent(page):
    page.client.post("/api/library?name=not.txt", content=b"Sera 240 metrekare.")
    for agent, ask in (("spyglass", "Do the task from the sources"), ("logbook", "Do the task. Use only")):
        page.model.answers["Check the work against"] = '{"verdict": "redo", "note": "Yılı da yaz."}'
        page.chat("Sera?", (agent, "Bul"))
        first, second = page.model.asked(ask)
        assert "Yılı da yaz." not in first and "Yılı da yaz." in second
    assert not any("Yılı da yaz." in query for query in page.model.asked("Write one English search query"))


def test_a_made_up_number_in_the_minutes_does_not_become_a_fact(page):
    page.call("POST", "/memory", 201, text="Bütçe 48210 TL")
    page.model.answers["Close the meeting"] = "- Bütçe 48210 TL.\n- Maliyet 98765 TL."
    meeting = page.call("POST", "/meetings", 202, topic="Bütçe")["meeting"]
    page.wait()
    record = page.call("GET", f"/meetings/{meeting}")
    assert [("98765" in w["tr"], "48210" in w["tr"]) for w in record["warnings"]] == [(True, False)]
    text = "\n".join(p.text for p in Document(BytesIO(minutes_file(record))).paragraphs)
    assert record["warnings"][0]["en"] in text
    page.model.answers["Answer the user directly"] = "Maliyet 98765 TL, bütçe 48210 TL."
    warning = page.chat("Maliyet ne?")["messages"][1]["warnings"][0]["tr"]
    assert "98765" in warning and "48210" not in warning


def test_a_meeting_from_an_older_version_still_exports():
    record = {"language": "en", "title": "x", "created": "2026-12-25T10:00:00", "summary": "- Done."}
    assert minutes_file({**record, "agenda": [], "lines": [], "jobs": [], "sources": []})


def test_the_text_of_a_document_is_not_copied_into_the_chat(page):
    page.client.post("/api/library?name=not.txt", content="Seranın alanı gizli.".encode())
    reply = page.chat("Sera alanı?", ("logbook", "Bak"))["messages"][1]
    assert reply["sources"][0]["title"] == "not.txt" and "gizli" not in json.dumps(reply["sources"])


def test_a_failed_second_try_keeps_the_first_result(page):
    task = page.call("POST", "/tasks", 201, title="Duyuru yaz", owner="quill")
    path = f"/tasks/{task['id']}"
    page.call("POST", f"{path}/run", 202, language="tr")
    page.wait()
    page.call("PUT", path, state="open")
    page.model.answers["Write the requested text"] = ""
    page.call("POST", f"{path}/run", 202, language="tr")
    page.wait()
    result = page.call("GET", "/tasks")[0]["result"]
    assert "Metin." in result["text"] and result["error"]["tr"] == "Model boş cevap verdi."


def test_a_running_task_can_be_stopped(page):
    task = page.call("POST", "/tasks", 201, title="Tara", owner="spyglass")
    page.model.gate.clear()
    page.call("POST", f"/tasks/{task['id']}/run", 202, language="tr")
    run = page.call("GET", "/tasks")[0]["run"]
    page.call("POST", f"/runs/{run}/stop", 204)
    page.model.gate.set()
    page.wait()
    stopped = page.call("GET", "/tasks")[0]
    assert stopped["state"] == "open" and stopped["result"]["error"]["tr"] == "Durduruldu."


def test_control_characters_do_not_break_a_word_file(page):
    page.client.post("/api/library?name=not.txt", content=b"Bir\x01iki")
    document = page.call("GET", "/library")[0]["id"]
    assert page.call("GET", f"/library/{document}/docx").content[:2] == b"PK"
    meeting = page.call("POST", "/meetings", 202, topic="Su\x01lama")["meeting"]
    page.wait()
    assert page.call("GET", f"/meetings/{meeting}/docx").content[:2] == b"PK"


def test_chats_are_listed_with_the_latest_first(page):
    first, second = page.chat("Bir")["id"], page.chat("İki")["id"]
    page.chat("Yine bir", chat=first)
    assert [chat["id"] for chat in page.call("GET", "/chats")] == [first, second]


def test_a_task_can_be_changed(page):
    task = page.call("POST", "/tasks", 201, title="Eski")
    changed = page.call("PUT", f"/tasks/{task['id']}", title="Yeni", due="2027-01-20")
    assert (changed["title"], changed["due"], changed["owner"]) == ("Yeni", "2027-01-20", "me")
    page.call("PUT", f"/tasks/{'a' * 32}", 404, title="Yok")


def test_chats_are_never_sent_to_a_tracing_service(page, monkeypatch):
    seen = []
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_ENDPOINT", "http://127.0.0.1:9")  # nothing may leave the computer if this fails
    get_env_var.cache_clear()
    monkeypatch.setattr("agent_crew.chat.plan_steps", lambda *_: seen.append(tracing_is_enabled()) or [])
    page.chat("x")
    get_env_var.cache_clear()
    assert seen == [False]


def test_the_archivist_finds_a_document_in_the_other_language(page):
    page.client.post("/api/library?name=not.txt", content="Seranın alanı 240 metrekare.".encode())
    page.model.answers["Write search words"] = "sera alanı greenhouse area"
    reply = page.chat("How big is the greenhouse?", ("logbook", "Look it up"))["messages"][1]
    assert [source["title"] for source in reply["sources"]] == ["not.txt"]


def test_the_archivist_still_searches_when_the_search_words_are_unusable(page):
    page.client.post("/api/library?name=not.txt", content="Seranın alanı 240 metrekare.".encode())
    page.model.answers["Write search words"] = ""
    reply = page.chat("Sera alanı nedir?", ("logbook", "Bak"))["messages"][1]
    assert [source["title"] for source in reply["sources"]] == ["not.txt"]


def test_no_search_words_are_asked_for_without_documents(page):
    page.chat("Sera alanı nedir?", ("logbook", "Bak"))
    assert page.model.asked("Write search words") == []


def test_the_writer_finds_a_document_in_the_other_language(page):
    page.client.post("/api/library?name=not.txt", content="Seranın alanı 240 metrekare.".encode())
    page.model.answers["Write search words"] = "sera alanı greenhouse area"
    page.chat("Write about the greenhouse", ("quill", "Write it"))
    assert "240 metrekare" in page.model.asked("Write the requested text")[0]


def test_a_meeting_finds_a_document_in_the_other_language(page):
    page.client.post("/api/library?name=not.txt", content=b"The greenhouse covers 240 square metres.")
    page.model.answers["Write search words"] = "sera alanı greenhouse area"
    meeting = hold_meeting(page, topic="Sera", members=["divider", "lens"])
    assert [source["title"] for source in meeting["sources"]] == ["not.txt"]


def test_a_document_named_in_the_task_is_searched_first(page):
    for number in range(5):
        page.client.post(f"/api/library?name=other{number}.txt", content=b"The meeting date and the next meeting.")
    page.client.post("/api/library?name=Lease.txt", content=b"Signed on 4 May, renewed on 9 May.")
    page.model.answers["Write search words"] = "meeting date next"
    page.chat("Ne zaman imzalandı?", ("logbook", "Find the day in lease.txt"))
    assert "Signed on 4 May" in page.model.asked("Do the task.")[0]


def test_work_sent_back_does_not_ask_for_the_same_search_words_again(page):
    page.client.post("/api/library?name=not.txt", content="Seranın alanı 240 metrekare.".encode())
    page.model.answers["Check the work against"] = '{"verdict": "redo", "note": "Kısa yaz."}'
    page.chat("Sera duyurusu yaz", ("quill", "Yaz"))
    assert len(page.model.asked("Write the requested text")) == 2
    assert len(page.model.asked("Write search words")) == 1


def test_everyday_words_of_the_request_do_not_push_the_right_document_away(page):
    for number in range(4):
        page.client.post(
            f"/api/library?name=other{number}.txt", content=b"Write to the team about the plan and the move."
        )
    page.client.post("/api/library?name=not.txt", content=b"Sunucu Helsinki'ye gidiyor.")
    page.model.answers["Write search words"] = "sunucu server"
    reply = page.chat("Write to the team about the move", ("logbook", "Look it up"))["messages"][1]
    assert [source["title"] for source in reply["sources"]] == ["not.txt"]
