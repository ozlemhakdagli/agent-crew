"""How a chat message is handled, as a LangGraph: plan -> work -> review (back to work once if needed) -> answer."""

from __future__ import annotations

import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .approvals import propose
from .crew import CREW, WORKERS, active, find_agent
from .desk import Desk, Outcome
from .llm import ServiceUnavailable, UnusableAnswer, parse_objects
from .messages import Message

MAX_STEPS = 3
PLAN = (
    "Decide who should handle the request. The agents:\n%s\n"
    "Answer only with a JSON list of at most 3 objects in working order: "
    '[{"agent": "short name", "task": "what exactly to do"}]. Use as few agents as possible, usually one. '
    "Answer [] when you can reply yourself: greetings, opinions, questions about this crew, about who you are or "
    "about the user's day."
)
USES = {
    "spyglass": "finds academic papers and evidence on a topic",
    "logbook": "answers from the user's own uploaded documents, notes and earlier decisions",
    "quill": "writes a text: e-mail, report, summary, announcement",
    "almanac": "turns a goal into tasks with dates",
    "divider": "works out amounts, budgets, percentages, durations",
}
REVIEW = (
    "Check the work against the request. Answer only with a JSON object: "
    '{"verdict": "good", "note": ""}. Use the verdict "redo" only when something important is missing or wrong, and '
    "say in the note, in one or two sentences, what to fix."
)


class State(TypedDict, total=False):
    steps: list[dict]
    done: list[dict]
    outcomes: list[Outcome]
    note: str
    reviewed: bool
    unchecked: bool
    answer: str


def plan_steps(desk: Desk, material: str) -> list[dict]:
    """The captain's plan, cleaned by code: known, active agents only and each at most once."""
    available = active(desk.store, WORKERS)
    if not re.search(r"\d", material) and "divider" in available:
        available.remove("divider")  # nothing to calculate without a number
    crew = "\n".join(f"- {agent}: {USES[agent]}" for agent in available)
    if "logbook" in available and (names := desk.document_names()):
        crew += f"\nDocuments that logbook can read: {names}. Give it every question they may answer."
    steps = []
    for item in parse_objects(desk.ask("compass", PLAN % crew, material)):
        agent, task = find_agent(item.get("agent")), str(item.get("task") or "").strip()
        if agent in available and agent not in [step["agent"] for step in steps]:
            steps.append({"agent": agent, "task": task[:300] or desk.request[:300]})
    return sorted(steps[:MAX_STEPS], key=lambda step: WORKERS.index(step["agent"]))  # the writer needs the findings


def crew_list(desk: Desk) -> str:
    return "Your crew:\n" + "\n".join(
        f"- {agent.name[desk.language]}: {agent.does[desk.language]}" for agent in CREW.values()
    )


def answer(desk: Desk, history: list[dict]) -> dict:
    talk = "\n".join(f"{'User' if m['role'] == 'user' else 'Crew'}: {m['text'][:600]}" for m in history[-6:])
    talk = f"Conversation so far:\n<data>{talk}</data>\n\n" if talk else ""
    for message in history:
        if message["role"] == "user":
            desk.support(message["text"])

    def plan(state: State) -> State:
        with desk.run.step(
            "compass", desk.words("İşi kimin yapacağına karar veriyor", "Deciding who does the work")
        ) as step:
            steps = plan_steps(desk, f"{talk}Request: {desk.request}")
            step["sent"] = [item["agent"] for item in steps]
        return {"steps": steps, "done": [], "outcomes": [], "note": "", "reviewed": False}

    def work(state: State) -> State:
        done, outcomes = list(state["done"]), list(state["outcomes"])
        redo = bool(state["note"])
        step = done.pop() if redo else state["steps"][len(done)]
        earlier = "\n\n".join(f"{CREW[item['agent']].name[desk.language]}: {item['text']}" for item in done)
        task = step["task"]
        if redo:
            old = outcomes.pop()
            earlier = f"{earlier}\n\nYour first version:\n{old.text}\n\nWhat the critic wants fixed: {state['note']}"
        outcome = desk.work(step["agent"], task, f"{talk}{earlier}".strip())
        done.append({"agent": step["agent"], "task": task, "text": outcome.text})
        return {"done": done, "outcomes": [*outcomes, outcome], "note": "", "reviewed": redo or state["reviewed"]}

    def review(state: State) -> State:
        last = state["done"][-1]
        with desk.run.step("lens", desk.words("Yapılan işi inceliyor", "Reviewing the work")) as step:
            material = f"Request: {desk.request}\n\nWork:\n<data>{last['text']}</data>"
            try:
                found = next(iter(parse_objects(desk.ask("lens", REVIEW, material))), {})
            except (ServiceUnavailable, UnusableAnswer):  # the work is done; a failed review must not throw it away
                return {"note": "", "reviewed": True, "unchecked": True}
            note = str(found.get("note") or "").strip()[:500]
            redo = str(found.get("verdict") or "").strip().lower() == "redo" and bool(note)
            step["note"] = note if redo else ""
        return {"note": note if redo else "", "reviewed": True}

    def finish(state: State) -> State:
        done = state["done"]
        if len(done) == 1 or (done and done[-1]["agent"] == "quill"):
            return {"answer": done[-1]["text"]}
        title = desk.words("Sonuçları topluyor", "Bringing the results together")
        with desk.run.step("compass", title if done else desk.words("Cevap yazıyor", "Writing the answer")):
            if done:
                found = "\n\n".join(f"{CREW[item['agent']].name[desk.language]}: {item['text']}" for item in done)
                ask = (
                    "Combine the findings into one short answer to the request. Do not name who found what and do not "
                    "repeat yourself. Keep source numbers such as [1] as they are."
                )
                return {"answer": desk.ask("compass", ask, f"Request: {desk.request}\n\n<data>{found}</data>")}
            ask = (
                "Answer the user directly and briefly. You know the situation below. Do not promise work "
                "that nobody started."
            )
            return {
                "answer": desk.ask(
                    "compass", ask, f"{crew_list(desk)}\n\n{desk.situation()}\n\n{talk}User: {desk.request}"
                )
            }

    def after_work(state: State) -> str:
        if len(state["done"]) < len(state["steps"]):
            return "work"
        checkable = state["done"][-1]["agent"] in ("spyglass", "logbook", "quill")
        return "review" if checkable and not state["reviewed"] and active(desk.store, ("lens",)) else "finish"

    graph = StateGraph(State)
    for name, node in (("plan", plan), ("work", work), ("review", review), ("finish", finish)):
        graph.add_node(name, node)
    graph.add_edge(START, "plan")
    graph.add_conditional_edges("plan", lambda state: "work" if state["steps"] else "finish", ["work", "finish"])
    graph.add_conditional_edges("work", after_work, ["work", "review", "finish"])
    graph.add_conditional_edges("review", lambda state: "work" if state["note"] else "finish", ["work", "finish"])
    graph.add_edge("finish", END)
    state = graph.compile().invoke({})

    warnings = desk.audit(state["answer"], any(o.cites for o in state["outcomes"])) if state["done"] else []
    if state.get("unchecked"):
        warnings.append(Message("not_reviewed").both())
    proposals = [proposal for outcome in state["outcomes"] for proposal in outcome.proposals]
    return {
        "text": state["answer"],
        "agents": [item["agent"] for item in state["done"]] or ["compass"],
        "work": state["done"],
        "sources": desk.source_list(),
        "warnings": warnings,
        "approvals": propose(desk.store, desk.run.id, proposals),
    }
