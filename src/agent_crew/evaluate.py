"""python -m agent_crew.evaluate [rounds]: does the coordinator give the work to the right agent?

`agent` in the file is who should do it; null means the coordinator should answer alone.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

from .chat import plan_steps
from .desk import Desk, Tools
from .library import Library
from .llm import HttpChatModel
from .messages import AppError
from .runs import Hub, Run
from .settings import load_settings
from .store import Store

# With a document in the library the coordinator has to tell questions about documents and about tasks apart.
DOCUMENT = b"The garden holds at most 120 people. The budget is 48,000."


def measure(cases: list[dict], model, folder: Path) -> list[dict]:
    store = Store(folder / "crew.db")
    library = Library(folder / "library")
    library.add("garden-notes.txt", DOCUMENT)
    tools = Tools(model, lambda query: [], library, store)
    rows = []
    for case in cases:
        run = Run(store.add("run", kind="chat", subject="", steps=[]), store, Hub())
        began = time.perf_counter()
        steps = plan_steps(Desk(tools, run, "tr", case["request"]), f"Request: {case['request']}")
        chosen = [step["agent"] for step in steps]
        wanted = [case["agent"]] if case["agent"] else []
        rows.append(
            {
                **case,
                "chosen": chosen,
                "exact": chosen == wanted,
                "included": set(wanted) <= set(chosen) and bool(wanted) == bool(chosen),
                "seconds": round(time.perf_counter() - began, 2),
            }
        )
    store.close()
    return rows


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 1  # answers vary a little, so more rounds are fairer
    cases = json.loads(Path("evaluation/requests.json").read_text(encoding="utf-8")) * rounds
    with tempfile.TemporaryDirectory() as folder:
        try:
            rows = measure(cases, HttpChatModel(load_settings()), Path(folder))
        except AppError as error:
            sys.exit(error.message.en)
    for row in rows:
        mark = "ok " if row["exact"] else "~  " if row["included"] else "NO "
        chosen = ", ".join(row["chosen"]) or "coordinator"
        print(f"{mark} {row['agent'] or 'coordinator':11} -> {chosen:28} {row['request'][:70]}")
    count = len(rows)
    print(f"\nExactly right: {sum(row['exact'] for row in rows)}/{count}")
    print(f"Right agent included: {sum(row['included'] for row in rows)}/{count}")
    print(f"Average time: {sum(row['seconds'] for row in rows) / count:.1f} s")


if __name__ == "__main__":
    main()
