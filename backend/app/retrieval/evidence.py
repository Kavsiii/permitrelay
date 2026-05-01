from dataclasses import dataclass
from datetime import date
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[3]
DISTRICTS = {"alder-west", "alder-east"}
ALIASES = {
    "market": ("booking", "book a park", "market"),
    "amplified": ("amplified", "speaker", "sound", "public address", "amplifier"),
    "power": ("electric", "power", "outlet"),
    "tents": ("tent", "canopy"),
    "food": ("food", "stall"),
    "cleanup": ("cleanup", "clean up", "litter"),
    "hours": ("close", "closing", "end time", "hours"),
    "access": ("access", "entry", "gate"),
    "closure": ("close a street", "road closure", "reroute vehicles"),
}


@dataclass(frozen=True)
class Line:
    id: str
    topic: str
    text: str
    layer: str
    effective: date
    ends: date | None
    district: str

    def valid(self, district, when):
        return self.district == district and self.effective <= when and (self.ends is None or when <= self.ends)


def read(path=None):
    path = path or ROOT / "backend/eval/fixtures/policies.json"
    result = []
    for i, item in enumerate(json.loads(path.read_text()), 1):
        topic, text, layer, since, until, district = item
        result.append(Line(f"{layer}-{i:02}", topic, text, layer, date.fromisoformat(since),
                           date.fromisoformat(until) if until else None, district))
    return result


def terms(question):
    clean = " ".join(re.findall(r"[a-z0-9]+", question.casefold()))
    found = {topic for topic, options in ALIASES.items() if any(
        re.search(r"\b" + option + r"\b", clean) for option in options)}
    if "amplified" in found and re.search(r"\b(where|send|submit|office|desk|apply)\b", clean):
        found = (found - {"market"}) | {"sound-office"}
    return found
