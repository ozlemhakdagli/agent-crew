"""python -m agent_crew.evaluate [rounds]: does the coordinator give the work to the right agents?

`agents` in the file are those who should do it; an empty list means that the coordinator should answer alone. The
prompt was improved by looking at the other requests, never at those marked `held_out`: these are only counted.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

from .chat import plan_steps
from .desk import Desk, Tools
from .evaluate_answers import FOLDER, read_documents, share
from .library import Library
from .llm import HttpChatModel
from .messages import AppError
from .runs import Hub, Run
from .settings import load_settings
from .store import Store


def measure(cases: list[dict], documents: dict[str, str], model, folder: Path) -> list[dict]:
    store = Store(folder / "crew.db")
    library = Library(folder / "library")
    for name, text in documents.items():
        library.add(name, text.encode())
    tools = Tools(model, lambda query: [], library, store)
    rows = []
    for case in cases:
        run = Run(store.add("run", kind="chat", subject="", steps=[]), store, Hub())
        began = time.perf_counter()
        steps = plan_steps(Desk(tools, run, case["language"], case["request"]), f"Request: {case['request']}")
        chosen, wanted = {step["agent"] for step in steps}, set(case["agents"])
        rows.append(
            {
                **case,
                "chosen": [step["agent"] for step in steps],
                "exact": chosen == wanted,
                "included": wanted <= chosen and bool(wanted) == bool(chosen),
                "seconds": round(time.perf_counter() - began, 2),
            }
        )
    store.close()
    return rows


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 1  # answers vary a little, so more rounds are fairer
    cases = json.loads((FOLDER / "requests.json").read_text(encoding="utf-8")) * rounds
    with tempfile.TemporaryDirectory() as folder:
        try:
            rows = measure(cases, read_documents(), HttpChatModel(load_settings()), Path(folder))
        except AppError as error:
            sys.exit(error.message.en)
    seen = [row for row in rows if not row.get("held_out")]
    for row in seen:
        mark = "ok " if row["exact"] else "~  " if row["included"] else "NO "
        wanted, chosen = (", ".join(agents) or "coordinator" for agents in (row["agents"], row["chosen"]))
        print(f"{mark} {wanted:20} -> {chosen:28} {row['request'][:70]}")
    held_out = [row for row in rows if row.get("held_out")]
    for title, group in (("Requests above", seen), ("Requests held out", held_out)):
        print(f"\n{title}")
        print(share("Exactly the right agents", sum(row["exact"] for row in group), len(group), rounds))
        print(share("Right agents included", sum(row["included"] for row in group), len(group), rounds))
    print(f"\nAverage time: {sum(row['seconds'] for row in rows) / len(rows):.1f} s")


if __name__ == "__main__":
    main()
