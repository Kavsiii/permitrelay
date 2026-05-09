from datetime import date
from urllib.parse import urlsplit

import httpx

from app.retrieval.evidence import Line


def reader(rows, url=""):
    if url:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.fragment:
            raise ValueError("NOTICE_URL needs an approved HTTPS catalogue URL.")

    def search(district, when, missing):
        if not url:
            return [row for row in rows if row.layer == "notices" and row.topic in missing
                    and row.valid(district, when)]
        try:
            with httpx.stream("GET", url, timeout=4, follow_redirects=False) as response:
                response.raise_for_status()
                payload = bytearray()
                for chunk in response.iter_bytes():
                    payload.extend(chunk)
                    if len(payload) > 32000:
                        raise ValueError("Notice catalogue exceeds 32 kB.")
            import json
            results = [Line(item["id"], item["topic"], item["text"], "notices",
                            date.fromisoformat(item["effective"]), date.fromisoformat(item["ends"]) if item.get("ends") else None,
                            item["district"]) for item in json.loads(payload)]
            return [row for row in results if row.valid(district, when) and row.topic in missing]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise RuntimeError("Approved notice catalogue unavailable.") from exc

    return search
