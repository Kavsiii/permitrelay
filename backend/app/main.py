import argparse
import json
import os
from datetime import date
from time import perf_counter

from dotenv import load_dotenv

from app.agent.graph import build
from app.cases import cases
from app.generation.verify import draft
from app.retrieval.evidence import DISTRICTS, ROOT, read
from app.retrieval.local import Local
from app.retrieval.notices import reader
from shared.llm import gemini


def comparison(graph):
    reports = {}
    for mode in ("plain", "gated", "full"):
        outcome = []
        for item, expected in cases():
            start = perf_counter()
            result = graph.invoke(item | {"mode": mode})
            outcome.append({"question": item["question"], "district": item["district"], "expected": expected,
                            "status": result["status"], "correct": result["status"] == expected,
                            "corrections": result.get("corrections", 0),
                            "ms": round((perf_counter() - start) * 1000, 3)})
        reports[mode] = outcome
    output = ROOT / "output"
    output.mkdir(exist_ok=True)
    (output / "compare.json").write_text(json.dumps(reports, indent=2))
    return {name: {"correct": sum(row["correct"] for row in rows), "tests": len(rows),
                   "correction_rounds": sum(row["corrections"] for row in rows)}
            for name, rows in reports.items()}


def main():
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("ask", "compare"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--fixture", action="store_true")
        cmd.add_argument("--live-answer", action="store_true")
    ask = sub.choices["ask"]
    ask.add_argument("question")
    ask.add_argument("--district", choices=sorted(DISTRICTS), default="")
    ask.add_argument("--as-of", type=date.fromisoformat)
    ask.add_argument("--mode", default="full", choices=["full", "plain", "gated"])
    args = parser.parse_args()
    try:
        rows = read()
        top = int(os.getenv("LOCAL_TOP_K", "3"))
        if not 1 <= top <= 10:
            raise ValueError("LOCAL_TOP_K needs to be between 1 and 10.")
        provider = gemini(os.getenv("GEMINI_API_KEY", ""), os.getenv("ANSWER_MODEL", "")) if args.live_answer else draft
        graph = build(Local(rows, args.fixture), reader(rows, "" if args.fixture else os.getenv("NOTICE_URL", "")),
                      top=top, generator=provider, corrections=int(os.getenv("MAX_CORRECTIONS", "1")),
                      redrafts=int(os.getenv("MAX_REDRAFTS", "1")))
        if args.command == "compare":
            output = comparison(graph)
        else:
            run = graph.invoke({"question": args.question, "district": args.district,
                                "day": args.as_of, "mode": args.mode})
            output = {key: run.get(key) for key in ("status", "answer", "citations", "events", "corrections", "redrafts")}
        print(json.dumps(output, indent=2))
    except (ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
