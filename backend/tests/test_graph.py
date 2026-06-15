from datetime import date

from app.agent.graph import build
from app.retrieval.evidence import read
from app.retrieval.local import Local
from app.retrieval.notices import reader

Q = "Where does the park market apply for amplified sound?"
BASE = {"question": Q, "district": "alder-west", "day": date(2026, 5, 9), "mode": "full"}


def make(**kwargs):
    rows = read()
    options = {"notices": reader(rows)} | kwargs
    return build(Local(rows, fixture=True), **options)


def test_scope_and_definition():
    graph = make()
    assert graph.invoke(BASE | {"day": None})["status"] == "clarify"
    assert graph.invoke(BASE | {"question": "What is amplified sound?"})["status"] == "direct"


def test_recovery_uses_the_current_notice():
    graph = make()
    new = graph.invoke(BASE)
    old = graph.invoke(BASE | {"day": date(2026, 4, 30)})
    assert new["status"] == old["status"] == "supported"
    assert "Culture Desk" in new["answer"] and "Events Desk" in old["answer"]
    assert new["corrections"] == 1 and "local:partial" in new["events"]


def test_notice_outage_and_unsupported_draft():
    def unavailable(*_):
        raise RuntimeError
    partial = make(notices=unavailable).invoke(BASE)
    assert partial["status"] == "partial" and "notice_unavailable" in partial["events"]
    held = make(generator=lambda *_: [{"line": "bogus", "claim": "invented"}]).invoke(BASE)
    assert held["status"] == "unsupported_draft"
    assert held["redrafts"] == 1 and not held["citations"]

def test_disabled_correction_leaves_a_partial_answer():
    graph = make(corrections=0)
    result = graph.invoke(BASE)
    assert result["status"] == "partial"
    assert result["corrections"] == 0 and "notices" not in result["events"]
