from typing import TypedDict, NotRequired
from datetime import date

from langgraph.graph import END, START, StateGraph

from app.retrieval.evidence import DISTRICTS, terms
from app.generation.verify import checked, choose, draft

DEFINITION = "Amplified sound is sound made louder with equipment such as a speaker."
HOLD = "The Alder Borough event office can confirm the remaining details."


class State(TypedDict):
    question: str
    district: str
    day: date | None
    mode: str
    topics: NotRequired[set]
    events: NotRequired[list]
    lines: NotRequired[list]
    status: NotRequired[str]
    answer: NotRequired[str]
    citations: NotRequired[list]
    corrections: NotRequired[int]
    redrafts: NotRequired[int]


def build(local, notices, top=3, generator=draft, corrections=1, redrafts=1):
    if corrections not in (0, 1) or redrafts not in (0, 1):
        raise ValueError("A run allows at most one correction and one redraft.")
    def gate(s):
        q = s["question"].casefold()
        topics = terms(q)
        if s["mode"] != "plain" and q.strip(" ?.") in {"what does amplified sound mean", "what is amplified sound"}:
            return {"status": "direct", "answer": DEFINITION, "events": ["direct"]}
        if s["district"] not in DISTRICTS:
            return {"status": "clarify", "answer": "Which Alder Borough district is the venue in?", "events": ["clarify"]}
        if s["day"] is None:
            return {"status": "clarify", "answer": "What is the event date?", "events": ["clarify"]}
        return {"topics": topics, "events": ["retrieve"], "corrections": 0, "redrafts": 0}

    def search(s):
        lines = local.search(s["question"], s["district"], s["day"], top, s["topics"])
        facts, _ = choose(lines, s["topics"])
        grade = "full" if facts and not (s["topics"] - facts.keys()) else "partial" if facts else "none"
        return {"lines": lines, "events": s["events"] + [f"local:{grade}"]}

    def recover(s):
        facts, _ = choose(s["lines"], s["topics"])
        missing = s["topics"] - facts.keys()
        if not missing:
            return {}
        events = s["events"] + ["rewrite"]
        try:
            related = notices(s["district"], s["day"], missing)
            events += ["notices"]
        except RuntimeError:
            related = []
            events += ["notice_unavailable"]
        rows = list(s["lines"]) + local.search(" ".join(sorted(missing)), s["district"], s["day"], top, missing) + related
        return {"lines": list({row.id: row for row in rows}.values()), "events": events, "corrections": 1}

    def answer(s):
        facts, conflict = choose(s["lines"], s["topics"])
        events = s["events"] + (["conflict"] if conflict else [])
        citations = [{"line": row.id, "effective": row.effective.isoformat()} for row in facts.values()]
        missing = sorted(s["topics"] - facts.keys())
        if not facts:
            status = "source_unavailable" if "notice_unavailable" in events else "no_evidence"
            return {"status": status, "answer": HOLD, "citations": [], "events": events}
        rows = checked(generator(facts), facts)
        edits = 0
        if not rows and s["mode"] == "full" and redrafts:
            edits = 1
            rows = checked(generator(facts), facts)
            events += ["redraft"]
        if not rows:
            return {"status": "unsupported_draft", "answer": HOLD, "citations": [],
                    "redrafts": edits, "events": events}
        text = " ".join(row["claim"] for row in rows)
        if missing:
            text += " Still open: " + ", ".join(missing) + ". " + HOLD
        return {"status": "partial" if missing else "supported", "answer": text,
                "citations": citations, "redrafts": edits, "events": events + ["checked"]}

    graph = StateGraph(State)
    graph.add_node("gate", gate)
    graph.add_node("search", search)
    graph.add_node("recover", recover)
    graph.add_node("answer", answer)
    graph.add_edge(START, "gate")
    graph.add_conditional_edges("gate", lambda s: "end" if s.get("status") else "search", {"end": END, "search": "search"})
    graph.add_conditional_edges("search", lambda s: "recover" if s["mode"] == "full" and corrections else "answer",
                                {"recover": "recover", "answer": "answer"})
    graph.add_edge("recover", "answer")
    graph.add_edge("answer", END)
    return graph.compile()
