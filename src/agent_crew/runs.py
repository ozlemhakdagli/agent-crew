"""Work runs in the background, one job at a time, and every step is announced while it happens."""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

from .messages import AppError, Message, Stopped
from .store import Store, now

log = logging.getLogger(__name__)
KEPT_EVENTS = 500


class Hub:
    """The latest events. Pages ask for what came after the last one they saw and wait for more."""

    def __init__(self):
        self._events: deque[dict] = deque(maxlen=KEPT_EVENTS)
        self._news = threading.Condition()
        self._last = int(time.time() * 1000)  # larger after every restart, so old pages notice

    def publish(self, **event) -> None:
        with self._news:
            self._last += 1
            self._events.append({"seq": self._last, **event})
            self._news.notify_all()

    def forget(self) -> None:
        """Drop the kept events; the numbers go on, so open pages do not notice."""
        with self._news:
            self._events.clear()

    def after(self, seq: int, wait: float = 0) -> dict:
        with self._news:
            if seq:
                self._news.wait_for(lambda: self._last > seq, timeout=wait)
            events = [event for event in self._events if event["seq"] > seq] if seq else []
            return {"last": self._last, "events": events}


class Run:
    """One job. `step` marks which agent is busy with what; between steps the job can be stopped."""

    def __init__(self, record: dict, store: Store, hub: Hub):
        self.id = record["id"]
        self.record = record
        self._store = store
        self._hub = hub
        self._stop = threading.Event()
        self._began = time.perf_counter()

    def begin(self) -> None:
        self._began = time.perf_counter()
        self.save(state="running")

    def stop(self) -> None:
        self._stop.set()

    def save(self, **changes) -> None:
        self.record.update(changes)
        self._store.update("run", self.id, **self.record)

    @contextmanager
    def step(self, agent: str, title: str) -> Iterator[dict]:
        if self._stop.is_set():
            raise Stopped("stopped")
        began = time.perf_counter()
        step = {"agent": agent, "title": title[:200], "at": now(), "offset": round(began - self._began, 2)}
        step |= {"seconds": 0.0, "state": "running"}
        self.record["steps"].append(step)
        self._tell(step)
        try:
            yield step
            step["state"] = "done"
        except BaseException:
            step["state"] = "failed"
            raise
        finally:
            step["seconds"] = round(time.perf_counter() - began, 2)
            self.save()
            self._tell(step)

    def announce(self, what: str) -> None:
        """Tell open pages that something they show has changed."""
        self._hub.publish(type="changed", what=what, subject=self.record["subject"])

    def _tell(self, step: dict) -> None:
        self._hub.publish(type="step", run=self.id, kind=self.record["kind"], subject=self.record["subject"], **step)


class Runner:
    def __init__(self, store: Store, hub: Hub):
        self._store = store
        self._hub = hub
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="crew")  # a local model has one pair of hands
        self._active: dict[str, Run] = {}
        self._claims = threading.Lock()
        self._gate = threading.Lock()  # no job starts while data is being deleted
        for run in store.all("run"):
            if run["state"] in ("queued", "running"):
                store.update("run", run["id"], state="failed", error=Message("interrupted").both())

    def start(self, kind: str, subject: str, title: str, work: Callable[[Run], None], failed=None) -> dict:
        """`subject` is the chat, task or meeting the run belongs to; `failed` hears about an error."""
        body = {"kind": kind, "subject": subject, "title": title[:200], "state": "queued", "steps": [], "error": None}
        with self._gate:
            run = Run(self._store.add("run", **body), self._store, self._hub)
            self._active[run.id] = run
        self._tell(run)
        self._pool.submit(self._work, run, work, failed)
        return {"id": run.id, "state": "queued"}

    def _work(self, run: Run, work: Callable[[Run], None], failed) -> None:
        run.begin()
        self._tell(run)
        error, state = None, "done"
        try:
            work(run)
        except AppError as problem:
            error, state = problem.message, "stopped" if isinstance(problem, Stopped) else "failed"
        except Exception as problem:  # the page must hear that it ended
            log.exception("run failed")
            error, state = Message("unexpected", name=type(problem).__name__), "failed"
        if error and failed:
            try:
                failed(error, state)
            except Exception:  # the job has to end all the same, or it would look busy for ever
                log.exception("the error could not be kept")
        self._active.pop(run.id, None)
        run.save(state=state, error=error.both() if error else None)
        self._tell(run)

    def _tell(self, run: Run) -> None:
        record = run.record
        self._hub.publish(type="run", run=run.id, kind=record["kind"], subject=record["subject"], state=record["state"])

    def stop(self, run_id: str) -> None:
        if run := self._active.get(run_id):
            run.stop()

    def busy(self, subject: str) -> bool:
        return any(run.record["subject"] == subject for run in list(self._active.values()))

    @contextmanager
    def claim(self, subject: str) -> Iterator[None]:
        """Refused while a job of this subject is waiting or running. Two requests cannot both get through."""
        with self._claims:
            if self.busy(subject):
                raise AppError("busy")
            yield

    @contextmanager
    def quiet(self) -> Iterator[None]:
        """Holds back new jobs. Refused while one is running or waiting."""
        with self._gate:
            if self._active:
                raise AppError("crew_busy")
            yield

    def close(self) -> None:
        for run in list(self._active.values()):
            run.stop()
        self._pool.shutdown(wait=True, cancel_futures=True)
