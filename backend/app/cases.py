from datetime import date


def cases():
    prefixes = ("", "For our event, ", "Please tell me: ", "I'm checking whether ", "Our question: ")
    raw = [
        ("what is amplified sound?", "", None, "direct"),
        ("can we use a speaker at the market?", "", None, "clarify"),
        ("can we use a speaker at the market?", "alder-west", None, "clarify"),
        ("can we bring a canopy?", "alder-west", "2026-05-09", "supported"),
        ("where do I apply for amplified sound?", "alder-west", "2026-05-09", "supported"),
        ("where do I apply for amplified sound?", "alder-west", "2026-04-30", "supported"),
        ("do we need a permit for a parade float?", "alder-west", "2026-05-09", "no_evidence"),
        ("where do I apply for amplified sound and use electricity?", "alder-east", "2026-05-09", "partial"),
    ]
    for index, (question, district, day, expected) in enumerate(raw):
        for prefix in prefixes:
            wording = prefix + question if index != 0 else question + ("?" if prefix else "")
            yield {"question": wording, "district": district, "day": date.fromisoformat(day) if day else None}, expected
