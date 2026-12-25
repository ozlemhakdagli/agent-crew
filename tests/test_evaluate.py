from conftest import FakeModel

from agent_crew.evaluate import measure


def test_the_right_agent_alone_counts_as_exact(tmp_path):
    model = FakeModel()
    model.plan = [{"agent": "quill", "task": "x"}, {"agent": "almanac", "task": "y"}]
    rows = measure([{"request": "a", "agent": a} for a in ("quill", "divider", None)], model, tmp_path)
    assert [(row["exact"], row["included"]) for row in rows] == [(False, True), (False, False), (False, False)]
