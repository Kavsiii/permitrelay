def test_empty_scope_cannot_claim_a_policy():
    from app.agent.graph import build
    from app.retrieval.evidence import read
    from app.retrieval.local import Local

    graph = build(Local(read(), fixture=True), lambda *_: [])
    reply = graph.invoke({"question": "Can we use a speaker?", "mode": "full", "district": "", "day": None})
    assert reply["status"] == "clarify" and reply["events"] == ["clarify"]
