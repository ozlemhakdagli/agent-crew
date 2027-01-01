"""python -m agent_crew.evaluate_answers [crew|one|all] [rounds]: are the answers complete, and are gaps admitted?

The facts that a good answer holds were written by hand; code looks for them. No facts means that the documents do not
answer the question, so the crew should say so. "one" and "all" ask a single agent instead, to compare.
"""

from __future__ import annotations

import json
import math
import re
import sys
import tempfile
import time
from pathlib import Path

from .chat import answer
from .checks import CITATION, LIST_NUMBER, NUMBER, unsupported
from .desk import CITE, Desk, Tools
from .library import Library
from .llm import BudgetedModel, HttpChatModel, UnusableAnswer
from .messages import AppError
from .runs import Hub, Run
from .settings import load_settings
from .sources import Source
from .store import Store

FOLDER = Path("evaluation")
# Wordings of "the documents do not say". Read the answers too: a list like this can miss one or be too kind.
GAP = re.compile(
    r"\b(?:yok|yer alm[ıi]|bulunm[aıu]|bulunam|belirtilm[ei]|geçm[ei]|içerm[ei]|verilm[ei]|yazm[ıa]|bilgi yok"
    r"|(?:do|does|did|is|are|was|were|has|have|can)(?: not|n['’]t) (?:\w+ )?"
    r"(?:have|mention|say|state|contain|include|provide|specif|list|give|answer|available|find|found|part)"
    r"|no (?:\w+ )?(?:information|mention|details?|data|answer)"
    r"|cannot (?:find|answer)|not (?:mentioned|stated|specified))"
)


def _plain(text: str) -> str:
    text = text.replace("İ", "i").replace("’", "'").lower()
    return re.sub(r"\s+", " ", re.sub(r"[*_`]", "", text))


def contains(text: str, wordings: list[str]) -> bool:
    """Any wording counts. 12 is not found in 120, 2.12 or 12.5; a word may have an ending, as Turkish words do."""
    text = _plain(text)
    for wording in map(_plain, wordings):
        end = r"(?!\d|[.,]\d)" if wording[-1].isdigit() else ""
        if re.search(rf"(?<!\w)(?<!\d[.,]){re.escape(wording)}{end}", text):
            return True
    return False


def admits_gap(text: str) -> bool:
    return bool(GAP.search(_plain(text)))


def interval(right: float, count: int) -> tuple[float, float]:
    """Wilson's 95% range: what the true share could be after so few questions."""
    z, share = 1.96, right / count
    middle = share + z * z / (2 * count)
    spread = z * math.sqrt(share * (1 - share) / count + z * z / (4 * count * count))
    return (middle - spread) / (1 + z * z / count), (middle + spread) / (1 + z * z / count)


def _alone(desk: Desk, sources: str) -> dict:
    material = f"Request of the user: {desk.request}\n\nSources:\n<data>{sources}</data>"
    text = desk.ask("logbook", f"Answer the request. {CITE}", material)
    return {"text": text, "agents": ["logbook"], "warnings": desk.audit(text, cites=True)}


def one_agent(desk: Desk, documents: dict[str, str]) -> dict:
    """The same search as the crew, but no plan, no other agents and no review."""
    return _alone(desk, desk.known(desk.request, 4))


def all_documents(desk: Desk, documents: dict[str, str]) -> dict:
    """No search either: everything is in the prompt. Only possible while the documents are short."""
    sources = "\n\n".join(f"[{n}] {name} (-)\n{text}" for n, (name, text) in enumerate(documents.items(), 1))
    desk.sources += [Source(name, name, None, text) for name, text in documents.items()]
    desk.support(sources)
    return _alone(desk, sources)


def whole_crew(desk: Desk, documents: dict[str, str]) -> dict:
    return answer(desk, [])


WAYS = {"crew": whole_crew, "one": one_agent, "all": all_documents}


def changed_numbers(rows: list[dict]) -> tuple[int, int]:
    """Make every number in the answers wrong by one in its last digit: how many does the auditor notice?"""
    noticed = count = 0
    for row in rows:
        text = LIST_NUMBER.sub("", CITATION.sub("", row["text"]))
        for number in NUMBER.findall(text):
            if len(number) > 1:  # single digits are never checked
                count += 1
                noticed += bool(unsupported(number[:-1] + str((int(number[-1]) + 1) % 10), row["evidence"]))
    return noticed, count


def measure(cases: list[dict], documents: dict[str, str], model, folder: Path, respond=whole_crew) -> list[dict]:
    store = Store(folder / "crew.db")
    library = Library(folder / "library")
    for name, text in documents.items():
        library.add(name, text.encode())
    rows = []
    for case in cases:
        counted = BudgetedModel(model, 30)
        run = Run(store.add("run", kind="chat", subject="", steps=[]), store, Hub())
        desk = Desk(Tools(counted, lambda query: [], library, store), run, case["language"], case["question"])
        began = time.perf_counter()
        try:
            result = respond(desk, documents)
        except UnusableAnswer as error:  # a bad answer is a result; an outage ends the measurement
            result = {"text": "", "agents": [], "warnings": [error.message.both()]}
        missing = [fact for fact in case["facts"] if not contains(result["text"], fact)]
        rows.append(
            {
                **case,
                "text": result["text"],
                "agents": result["agents"],
                "warnings": result["warnings"],
                "evidence": desk.evidence(),
                "found": len(case["facts"]) - len(missing),
                "missing": missing,
                "admits": admits_gap(result["text"]),
                "calls": counted.calls,
                "seconds": round(time.perf_counter() - began, 2),
            }
        )
    store.close()
    return rows


def read_documents() -> dict[str, str]:
    return {path.name: path.read_text(encoding="utf-8") for path in sorted((FOLDER / "documents").glob("*.md"))}


def share(name: str, right: int, count: int, rounds: int = 1) -> str:
    """Asking the same again says more about these questions, but nothing about others: the range stays as wide."""
    low, high = interval(right / rounds, count // rounds)
    return f"{name}: {right}/{count} = {right / count:.0%} (95% range {low:.0%} to {high:.0%})"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    way = next((word for word in sys.argv[1:] if word in WAYS), "crew")
    rounds = next((int(word) for word in sys.argv[1:] if word.isdigit()), 1)
    cases = json.loads((FOLDER / "answers.json").read_text(encoding="utf-8")) * rounds
    with tempfile.TemporaryDirectory() as folder:
        try:
            rows = measure(cases, read_documents(), HttpChatModel(load_settings()), Path(folder), WAYS[way])
        except AppError as error:
            sys.exit(error.message.en)
    for row in rows:
        facts = len(row["facts"])
        mark = f"{row['found']}/{facts}" if facts else "ok " if row["admits"] else "NO "
        missing = "; ".join(fact[0] for fact in row["missing"])
        print(f"{mark} {row['question'][:90]}" + (f"  missing: {missing}" if missing else ""))
    asked = [row for row in rows if row["facts"] and not row.get("steps")]
    steps = [row for row in rows if row.get("steps")]
    open_ones = [row for row in rows if not row["facts"]]
    print()
    print(share("Complete answers", sum(not row["missing"] for row in asked), len(asked), rounds))
    print(f"Facts found: {sum(row['found'] for row in asked)}/{sum(len(row['facts']) for row in asked)}")
    right = sum(row["admits"] for row in open_ones)
    print(share("Says that the documents do not answer", right, len(open_ones), rounds))
    right = sum(not row["missing"] for row in steps)
    print(share("Right results that need more than looking up", right, len(steps), rounds))
    if (changed := changed_numbers(asked))[1]:
        print(share("Wrong numbers that the auditor notices", *changed))
    seconds, calls = (sum(row[key] for row in rows) / len(rows) for key in ("seconds", "calls"))
    print(f"Average: {seconds:.1f} s, {calls:.1f} calls")
    results = FOLDER / "results"  # not committed
    results.mkdir(exist_ok=True)
    path = results / f"answers-{way}-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Every answer: {path}")


if __name__ == "__main__":
    main()
