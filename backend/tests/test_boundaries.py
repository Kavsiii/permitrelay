def test_empty_scope_cannot_claim_a_policy():
    from app.agent.graph import build
    from app.retrieval.evidence import read
    from app.retrieval.local import Local

    graph = build(Local(read(), fixture=True), lambda *_: [])
    reply = graph.invoke({"question": "Can we use a speaker?", "mode": "full", "district": "", "day": None})
    assert reply["status"] == "clarify" and reply["events"] == ["clarify"]


def test_identical_date_conflict_has_no_winner():
    from app.generation.verify import choose
    from app.retrieval.evidence import Line
    from datetime import date

    when = date(2026, 9, 1)
    lines = [Line(f"record-{i}", "access", f"Use gate {i}", "parks", when, None, "alder-west") for i in (1, 2)]
    facts, conflict = choose(lines, {"access"})
    assert not facts and conflict == {"access"}
