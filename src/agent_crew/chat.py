"""How a chat message is handled, as a LangGraph: plan -> work -> review (back to work once if needed) -> answer."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langsmith import tracing_context

from .approvals import propose
from .crew import CREW, WORKERS, active, find_agent
from .desk import Desk, Outcome
from .llm import ServiceUnavailable, UnusableAnswer, parse_objects
from .messages import Message

MAX_STEPS = 3
TALK_MESSAGES, TALK_CHARS = 6, 4500  # what the crew sees of the chat so far
PLAN = (
    "Decide who should handle the request. The agents:\n%s\n"
    "Answer only with a JSON list of at most 3 objects in working order: "
    '[{"agent": "short name", "task": "what exactly to do"}]. Use as few agents as possible, usually one. '
    "Answer [] when you can reply yourself: greetings, opinions, questions about this crew or about who you are. "
    "You see the user's task list yourself, so also answer [] when they ask what they have to do, what is planned, "
    "what is due or what is late. Also answer [] for news, weather, prices and other current facts: nobody in the crew "
    "can look up those."
)
USES = {
    "spyglass": "finds academic papers and evidence on a topic; not for news or current events",
    "logbook": "answers from the user's own uploaded documents, notes and earlier decisions, also with the amounts, "
    "budgets and dates they state",
    "quill": "writes a text: e-mail, report, summary, announcement",
    "almanac": "turns a goal into tasks with dates",
    "divider": "works out a result that is written nowhere yet: a sum, a difference, a percentage, the days between "
    "two dates. It finds the numbers in the request or in the documents by itself.",
}
REVIEW = (
    "Check the work against the request. Answer only with a JSON object: "
    '{"verdict": "good", "note": ""}. Use the verdict "redo" only when something important is missing or wrong, and '
    "say in the note, in one or two sentences, what to fix. The user sees the titles and links of the sources below "
    "the work, so never ask for them."
)
COMBINE = (
    "Combine the findings into one short answer to the request. Do not name who found what and do not "
    "repeat yourself. Keep source numbers such as [1] as they are."
)
REPLY = (
    "Answer the user directly and briefly. You know the situation below. Do not promise work that nobody started. "
    "You have no access to news, weather, prices or anything else that is current. Never guess it: say that you cannot "
    "look it up."
)
CHECKABLE = ("spyglass", "logbook", "quill")


@dataclass(frozen=True)
class Context:
    """What stays the same while one message is handled."""

    desk: Desk
    talk: str  # the last messages of the chat


class State(TypedDict, total=False):
    steps: list[dict]
    done: list[dict]
    outcomes: list[Outcome]
    note: str
    reviewed: bool
    unchecked: bool
    answer: str


def plan_steps(desk: Desk, material: str) -> list[dict]:
    """The coordinator's plan, cleaned by code: known, active agents only and each at most once."""
    available = active(desk.store, WORKERS)
    if "divider" in available and not re.search(r"\d", material) and not desk.document_names():
        available.remove("divider")  # no number in the request and no document to find one in
    crew = "\n".join(f"- {agent}: {USES[agent]}" for agent in available)
    if "logbook" in available and (names := desk.document_names()):
        crew += f"\nDocuments that logbook can read: {names}. Give it every question they may answer, but "
        crew += "never about the user's tasks and due dates, nor about this crew."
    steps = []
    for item in parse_objects(desk.ask("compass", PLAN % crew, material)):
        agent, task = find_agent(item.get("agent")), str(item.get("task") or "").strip()
        if agent in available and agent not in [step["agent"] for step in steps]:
            steps.append({"agent": agent, "task": task[:300] or desk.request[:300]})
    return sorted(steps[:MAX_STEPS], key=lambda step: WORKERS.index(step["agent"]))  # the writer needs the findings


def _findings(desk: Desk, done: list[dict]) -> str:
    return "\n\n".join(f"{CREW[item['agent']].name[desk.language]}: {item['text']}" for item in done)


def _plan(state: State, runtime: Runtime[Context]) -> State:
    desk = runtime.context.desk
    with desk.run.step(
        "compass", desk.words("İşi kimin yapacağına karar veriyor", "Deciding who does the work")
    ) as step:
        steps = plan_steps(desk, f"{runtime.context.talk}Request: {desk.request}")
        step["sent"] = [item["agent"] for item in steps]
    return {"steps": steps, "done": [], "outcomes": [], "note": "", "reviewed": False}


def _work(state: State, runtime: Runtime[Context]) -> State:
    """The next step of the plan, or the last one again when the reviewer sent it back."""
    desk = runtime.context.desk
    done, outcomes, note = list(state["done"]), list(state["outcomes"]), state["note"]
    if note:
        step, first = done.pop(), outcomes.pop()
        extra = f"\n\nYour first version:\n{first.text}\n\nWhat the critic wants fixed: {note}\n"
        extra += "Add no claim that is not in the material: a short text is better than a made-up one."
    else:
        step, extra = state["steps"][len(done)], ""
    before = f"{runtime.context.talk}{_findings(desk, done)}{extra}".strip()
    outcome = desk.work(step["agent"], step["task"], before)
    done.append({"agent": step["agent"], "task": step["task"], "text": outcome.text})
    return {"done": done, "outcomes": [*outcomes, outcome], "note": ""}


def _review(state: State, runtime: Runtime[Context]) -> State:
    desk = runtime.context.desk
    with desk.run.step("lens", desk.words("Yapılan işi inceliyor", "Reviewing the work")) as step:
        material = f"Request: {desk.request}\n\nWork:\n<data>{state['done'][-1]['text']}</data>"
        try:
            found = next(iter(parse_objects(desk.ask("lens", REVIEW, material))), {})
        except (ServiceUnavailable, UnusableAnswer):  # the work is done; a failed review must not throw it away
            return {"note": "", "reviewed": True, "unchecked": True}
        redo = str(found.get("verdict") or "").strip().lower() == "redo"
        step["note"] = str(found.get("note") or "").strip()[:500] if redo else ""
    return {"note": step["note"], "reviewed": True}


def _finish(state: State, runtime: Runtime[Context]) -> State:
    desk, done = runtime.context.desk, state["done"]
    if done and (len(done) == 1 or done[-1]["agent"] == "quill"):
        return {"answer": done[-1]["text"]}
    if done:
        title = desk.words("Sonuçları topluyor", "Bringing the results together")
        ask, material = COMBINE, f"Request: {desk.request}\n\n<data>{_findings(desk, done)}</data>"
    else:
        title = desk.words("Cevap yazıyor", "Writing the answer")
        crew = "\n".join(f"- {agent.name[desk.language]}: {agent.does[desk.language]}" for agent in CREW.values())
        talk = f"{runtime.context.talk}User: {desk.request}"
        ask, material = REPLY, f"Your crew:\n{crew}\n\n{desk.situation()}\n\n{talk}"
    with desk.run.step("compass", title):
        return {"answer": desk.ask("compass", ask, material)}


def _after_work(state: State, runtime: Runtime[Context]) -> str:
    if len(state["done"]) < len(state["steps"]):
        return "work"
    if state["reviewed"] or state["done"][-1]["agent"] not in CHECKABLE:
        return "finish"
    return "review" if active(runtime.context.desk.store, ("lens",)) else "finish"


def _build_graph():
    graph = StateGraph(State, context_schema=Context)
    for name, node in (("plan", _plan), ("work", _work), ("review", _review), ("finish", _finish)):
        graph.add_node(name, node)
    graph.add_edge(START, "plan")
    graph.add_conditional_edges("plan", lambda state: "work" if state["steps"] else "finish", ["work", "finish"])
    graph.add_conditional_edges("work", _after_work, ["work", "review", "finish"])
    graph.add_conditional_edges("review", lambda state: "work" if state["note"] else "finish", ["work", "finish"])
    graph.add_edge("finish", END)
    return graph.compile()


GRAPH = _build_graph()


def _talk(desk: Desk, history: list[dict]) -> str:
    """The latest messages, the newest in full: "turn this into a report" means the whole answer before it."""
    lines, room = [], TALK_CHARS
    for message in reversed(history[-TALK_MESSAGES:]):
        if room > 0:
            who, text = ("User", message["text"]) if message["role"] == "user" else ("Crew", desk.recall(message))
            lines.append(f"{who}: {text[:room]}")
            room -= len(text)
    return "\n".join(reversed(lines))


def answer(desk: Desk, history: list[dict]) -> dict:
    talk = _talk(desk, history)
    talk = f"Conversation so far:\n<data>{talk}</data>\n\n" if talk else ""
    for message in history:
        if message["role"] == "user":
            desk.support(message["text"])
    with tracing_context(enabled=False):  # LangGraph would otherwise report to LangSmith if the shell is set up for it
        state = GRAPH.invoke({}, context=Context(desk, talk))

    done, outcomes = state["done"], state["outcomes"]
    warnings = desk.audit(state["answer"], any(outcome.cites for outcome in outcomes))
    if state.get("unchecked"):
        warnings.append(Message("not_reviewed").both())
    proposals = [proposal for outcome in outcomes for proposal in outcome.proposals]
    return {
        "text": state["answer"],
        "agents": [item["agent"] for item in done] or ["compass"],
        "work": done,
        "sources": desk.source_list(state["answer"]),
        "warnings": warnings,
        "approvals": propose(desk.store, desk.run.id, desk.checked(proposals, warnings)),
    }
