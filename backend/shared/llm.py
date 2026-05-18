import json
import re

import httpx


def gemini(key, model):
    if not key or not re.fullmatch(r"gemini-[a-z0-9][a-z0-9.-]*", model):
        raise ValueError("Set GEMINI_API_KEY and ANSWER_MODEL.")

    def generate(facts):
        packet = [{"line": row.id, "claim": row.text} for row in facts.values()]
        try:
            response = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key}, timeout=7, json={
                    "contents": [{"parts": [{"text": "Return the approved claims verbatim as a JSON array. "
                                            + json.dumps(packet, ensure_ascii=False)}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                })
            response.raise_for_status()
            parts = response.json()["candidates"][0]["content"]["parts"]
            return json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
            return []
    return generate
