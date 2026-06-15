# PermitRelay

PermitRelay is a desk assistant for volunteers who answer event-permit questions at a community market help desk. It asks for the venue's district and the event date before it looks anything up, answers only with cited lines from the park handbook and approved notices, and says plainly which part of a question is still open when the sources do not cover it.

## Purpose

Volunteers at a market help desk often work from a printed park guide. Permit rules change through short notices that the guide does not reflect, and the two districts in the borough follow different rules. A typical failure looks like this: a market organizer asks where to send an amplified-sound application, the volunteer reads the guide and names the Events Desk, but a notice moved sound applications to the Culture Desk for events on or after May 1. The answer depends on which district the market is in and on the event date, and a general-purpose assistant that answers without asking will be right for some organizers and wrong for others.

I built PermitRelay for that volunteer. All rules describe the fictional Alder Borough, with two districts (Alder West and Alder East) whose rules differ. The assistant is a small LangGraph state machine with four steps: a gate that asks for missing scope, a local handbook search filtered by district and date, one corrective lookup against approved notices when the handbook only covers part of the question, and a release check that lets through only claims copied exactly from a cited line. The volunteer gets one of seven statuses, so it is always clear whether the reply is a full answer, a partial one, or a handoff to the event office.

## Prerequisites

- Python 3.12 and [uv](https://docs.astral.sh/uv/).
- Nothing else for `--fixture`, which uses a deterministic keyword ranker and the checked-in notices. No network access and no credentials.
- For MiniLM handbook search (the default without `--fixture`), network access on first use so Chroma can download the ONNX build of `all-MiniLM-L6-v2`.
- Optional: an HTTPS notice catalogue that you maintain. Without one, the approved notices come from [`policies.json`](backend/eval/fixtures/policies.json).
- Optional: a Gemini API key and a `gemini-*` model name to have Gemini write the draft.

Settings come from a `.env` file at the repository root (copy [`.env.example`](.env.example)):

| Variable | Default | Meaning |
|---|---|---|
| `LOCAL_TOP_K` | `3` | Handbook lines returned per search. Must be 1 to 10. |
| `MAX_CORRECTIONS` | `1` | Corrective notice lookups per run. Only 0 or 1 is accepted. |
| `MAX_REDRAFTS` | `1` | Redrafts after a failed release check. Only 0 or 1 is accepted. |
| `NOTICE_URL` | empty | Optional HTTPS URL of a notice catalogue. Ignored with `--fixture`. |
| `GEMINI_API_KEY`, `ANSWER_MODEL` | empty | Used with `--live-answer`. |

## Architecture

Project type: Self-RAG gate. A LangGraph agent decides whether a question needs retrieval at all, grades what it retrieved, makes one corrective lookup when the evidence is incomplete, and releases only claims that match a cited source.

```
question + district + event date
   │
   ▼
gate ── definition question (gated/full modes) ─────────────▶ direct
   │ ── unknown district ────────────────────────────────────▶ clarify: "Which district?"
   │ ── no date ─────────────────────────────────────────────▶ clarify: "What is the event date?"
   ▼
search: handbook lines valid for this district on this date, top LOCAL_TOP_K
   │    graded local:full / local:partial / local:none against the question's topics
   ▼
recover (full mode, at most once): for the missing topics only
   │    second handbook search + approved notices; notice failure is recorded, local facts kept
   ▼
answer
   choose(): per topic, keep the latest effective line; equal dates with different text = conflict
   draft → checked(): every claim must equal its cited line's text, every settled fact covered once
   failed check → one redraft (full mode) → still failing → unsupported_draft
   ▼
supported │ partial ("Still open: ...") │ no_evidence │ source_unavailable │ unsupported_draft
```

### Evidence model

[`evidence.py`](backend/app/retrieval/evidence.py) loads policy lines with a topic, text, layer (`parks` for the handbook or `notices`), effective date, optional end date and district. A line applies only if its district matches and the event date falls inside its effective window. The fixture holds 16 lines across both districts and nine topics, including two sound-office notices for Alder West: one that ends on April 30 (Events Desk) and one effective from May 1 (Culture Desk).

Topics are detected from aliases, so "speaker", "public address" and "amplifier" all map to `amplified`. When a sound question also asks where, to whom or how to apply, the topic set gains `sound-office`, because the handbook says only that sound needs a separate application and the office that receives it is in a notice.

### The graph

[`graph.py`](backend/app/agent/graph.py) compiles four nodes with LangGraph and carries an `events` list through the state, so each reply shows the route it took (for example `retrieve`, `local:partial`, `rewrite`, `notices`, `checked`).

The gate runs before any retrieval. In `gated` and `full` modes, a plain definition question ("What is amplified sound?") gets a fixed definition without retrieval. Otherwise the gate asks for the district if it is missing or unknown, then for the date.

The local search in [`local.py`](backend/app/retrieval/local.py) filters handbook lines to the ones valid for the district and date first and ranks only those. With MiniLM, each run builds an ephemeral Chroma collection and queries it with a `line ∈ eligible` filter. With `--fixture`, lines whose topic matches the question come first, followed by word overlap.

The recover node runs only in `full` mode and only when topics are still missing. It searches the handbook again with the missing topics as the query and asks the notice reader for notices on those topics, merges the results with what it already had, and removes duplicates by line ID. The notice reader in [`notices.py`](backend/app/retrieval/notices.py) uses the fixture notices, or fetches the configured catalogue over HTTPS. Any failure there becomes a `notice_unavailable` event, and the local lines found so far stay in play.

### Release check

[`verify.py`](backend/app/generation/verify.py) groups the evidence by topic and keeps the most recent effective line for each. If two lines share the latest date and say different things, the topic is marked as a conflict and left open rather than picking one. The draft is a list of `{line, claim}` records. The built-in draft copies each settled line. The Gemini draft in [`shared/llm.py`](backend/shared/llm.py) is asked to return the same records verbatim in JSON mode, and returns an empty list on any HTTP or parsing error. The check passes only if every record cites a known line, every claim equals that line's text exactly, and every settled fact is covered once. Topics with no settled line are listed after the answer under "Still open", followed by a pointer to the event office.

## The hard parts and how I solved them

| Hard part | How I solved it |
|---|---|
| The right office depends on the event date. The Alder West sound application went to the Events Desk through April 30 and to the Culture Desk from May 1, and an answer without a date is right only by luck. | Every line carries an effective date, an optional end date and a district, and the search filters on all three before ranking. The gate refuses to search until both district and date are known. A test runs the same question for April 30 and May 9 and checks for "Events Desk" and "Culture Desk" respectively. |
| Two current sources can disagree with the same effective date. Choosing either one would present a guess as policy. | `choose()` keeps the most recent line per topic and, if several lines share that date with different text, marks the topic as conflicted and leaves it out of the settled facts. The reply then lists the topic under "Still open". A test with two same-day gate instructions checks that neither wins. |
| The handbook often answers half of a question. It says sound needs a separate application but not where to send it, so a pure handbook answer is incomplete, and a pure notice search loses the handbook half. | The search node grades the local evidence as full, partial or none against the question's topics. Recovery fetches only the missing topics and merges them with the local lines, so the final answer cites both the handbook line and the notice. On the 40-case replay this single corrective round turned 10 partial replies into supported ones and 5 empty replies into honest partial ones. |
| An external notice source can fail or misbehave. Waiting on it, following a redirect to an unapproved host, or reading an unbounded response would all hurt a live desk. | The notice URL must be HTTPS with a host and no credentials or fragment. The reader does not follow redirects, times out after 4 seconds, stops reading after 32 kB, and validates every record's fields. Any failure is converted into a `notice_unavailable` event: the run still answers from the handbook, and if there is nothing local either the status is `source_unavailable` instead of `no_evidence`. A test simulates an outage and gets a partial answer with the event recorded. |
| A draft can look fluent and still change a policy statement or cite a line that does not exist. | The release check compares each claim with its cited line character for character and requires every settled fact to be covered once. A failed draft gets exactly one redraft in full mode, and a second failure returns `unsupported_draft` with no citations and the event-office handoff. A test feeds a generator that cites a made-up line and checks for one redraft and an empty citation list. |
| Corrective loops can keep searching or rewriting until something passes. | Corrections and redrafts are each capped at one, and `build()` rejects any other value. A question with no evidence anywhere, such as a parade float permit, stays `no_evidence` after one search, and a test checks that no correction round is spent on it. |
| Some questions should never trigger retrieval. A definition does not depend on district or date, while a policy question without scope should never be answered. | The gate handles both before search: definitions get a fixed answer in gated and full modes, and missing scope gets a clarifying question. A test checks that an empty district and date produce a single `clarify` event and nothing else. |

## Evals & results

### Three modes on 40 questions

[`cases.py`](backend/app/cases.py) builds 40 questions from eight base questions, each asked with five different lead-ins ("For our event, ", "Please tell me: " and so on). They cover a definition, missing district, missing date, a handbook-only question, the sound office on May 9 and on April 30, a topic with no evidence (parade floats), and an Alder East question that only notices can partly answer. Each mode runs the same graph with features switched off:

- `plain`: no definition route and no corrective lookup.
- `gated`: adds the definition route.
- `full`: adds the corrective lookup and the redraft.

Results from a real run with the built-in draft:

| Mode | Expected status | Correction rounds |
|---|---:|---:|
| Plain | 20/40 | 0 |
| Gated | 25/40 | 0 |
| Full | 40/40 | 15 |

I ran the comparison twice, once with the fixture ranker and once with MiniLM handbook search, and both runs gave identical counts.

### Where the plain and gated modes fail

| Expected status | Cases | Plain returned | Gated returned | Full returned |
|---|---:|---|---|---|
| `direct` (definition) | 5 | `clarify` (5) | `direct` (5) | `direct` (5) |
| `clarify` | 10 | `clarify` (10) | `clarify` (10) | `clarify` (10) |
| `supported`, handbook only | 5 | `supported` (5) | `supported` (5) | `supported` (5) |
| `supported`, needs a notice | 10 | `partial` (10) | `partial` (10) | `supported` (10) |
| `no_evidence` | 5 | `no_evidence` (5) | `no_evidence` (5) | `no_evidence` (5) |
| `partial` (Alder East) | 5 | `no_evidence` (5) | `no_evidence` (5) | `partial` (5) |

Without the definition route, a definition question is treated as a policy question and the volunteer is asked for a district that does not matter. Without the corrective lookup, every question that needs a notice stops at the handbook. That is still a partial answer with the gap named, which is a safer failure than a guessed office. The 15 correction rounds in full mode are all spent on questions that needed them; the handbook-only and no-evidence questions used none.

### The effective-date check

Same question, same district, two dates:

| Event date | Answer | Citations |
|---|---|---|
| 2026-04-30 | "Amplified sound needs a separate application from the park booking. Through April 30, send the sound application to the Events Desk." | `parks-02`, `notices-04` |
| 2026-05-09 | "... For events on or after May 1, send the sound application to the Culture Desk." | `parks-02`, `notices-03` |

Median time per question was under half a millisecond in every mode, because the draft is local. These results use the built-in draft; I have not recorded a replay with the Gemini draft.

### Tests

Seven tests cover the scope gate and definition route, the April and May offices, the notice outage, the unsupported draft and its single redraft, correction switched off, a same-date conflict, and the no-evidence question that must not spend a correction.

```sh
cd backend
uv run python -m pytest -q          # 7 passed
```

## Usage

Set up from `backend/`:

```sh
cd backend
uv venv --python 3.12
uv pip install -r requirements.txt -r requirements-dev.txt
```

Ask without scope and get a clarifying question:

```sh
uv run python -m app.main ask "Can we use a speaker at the Saturday market?" --fixture
```

Ask with district and date:

```sh
uv run python -m app.main ask "Where does the market apply for amplified sound?" \
  --district alder-west --as-of 2026-04-30 --fixture
```

```json
{
  "status": "supported",
  "answer": "Amplified sound needs a separate application from the park booking. Through April 30, send the sound application to the Events Desk.",
  "citations": [
    {"line": "parks-02", "effective": "2026-01-01"},
    {"line": "notices-04", "effective": "2026-01-01"}
  ],
  "events": ["retrieve", "local:partial", "rewrite", "notices", "checked"],
  "corrections": 1,
  "redrafts": 0
}
```

Change `--as-of` to `2026-05-09` to see the Culture Desk notice take over. Try `--district alder-east` to see a partial answer with the open topic named, or `--mode plain` and `--mode gated` to see the same question with features turned off.

Options on `ask`: `--district` (`alder-west` or `alder-east`), `--as-of YYYY-MM-DD`, `--mode` (`full`, `gated` or `plain`, default `full`), `--fixture` for the keyword ranker and local notices, and `--live-answer` to have Gemini write the draft (the release check still applies).

To use a notice catalogue you maintain, set `NOTICE_URL` to an HTTPS URL that returns a JSON array of objects with `id`, `topic`, `text`, `effective`, optional `ends`, and `district`, and run without `--fixture`.

Run the three-mode comparison:

```sh
uv run python -m app.main compare --fixture
uv run python -m app.main compare            # MiniLM handbook search
```

It prints the summary and writes `output/compare.json` at the repository root with every question's expected and returned status, correction count and timing for each mode.
