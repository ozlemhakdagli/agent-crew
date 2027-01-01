"""What the pages and the background jobs share while the app runs."""

from __future__ import annotations

from dataclasses import dataclass

from .desk import Tools
from .library import Library
from .llm import BudgetedModel, HttpChatModel
from .runs import Hub, Runner
from .settings import Settings
from .sources import SearchFunction
from .store import Store


@dataclass(frozen=True)
class Services:
    settings: Settings
    model: HttpChatModel
    papers: SearchFunction
    store: Store
    library: Library
    hub: Hub
    runner: Runner

    def tools(self) -> Tools:
        """Fresh for every run, so each run has its own call limit."""
        return Tools(BudgetedModel(self.model, self.settings.max_llm_calls), self.papers, self.library, self.store)

    def close(self) -> None:
        """First the work, then the database: a job that is stopped still writes down how it ended."""
        self.runner.close()
        self.store.close()

    def changed(self, what: str, subject: str = "") -> None:
        """Tell open pages that something they show has changed."""
        self.hub.publish(type="changed", what=what, subject=subject)

    def remove(self, kind: str, item_id: str, what: str) -> None:
        """Delete an item together with its runs, because their titles and steps repeat what the user wrote."""
        with self.runner.claim(item_id):
            self.store.delete(kind, item_id)
            self.store.clear("run", "subject", item_id)
        self.changed(what)
