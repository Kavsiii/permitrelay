# PermitRelay

A volunteer staffing a market help desk may have an old park guide open when a newer notice changes where the sound form goes. PermitRelay is a small desk tool for that situation. It asks for the district and date, cites the relevant lines, and tells the volunteer which part still needs confirmation.

All permit materials describe fictional Alder Borough. The two test districts have different rules.

## Architecture

~~~text
scope check -> local policy lookup -> approved notices if evidence is incomplete
                                 -> verify each claim against its source line
                                 -> supported answer, partial reply, or handoff
~~~

The CLI uses Python 3.12, LangGraph for routing, and Chroma with MiniLM for local search. Fixture mode uses local scripted ranking. The full graph allows one corrective lookup and one redraft. The verifier accepts approved statements with matching citation IDs.

## Setup

~~~sh
cd backend
uv venv --python 3.12
uv pip install -r requirements.txt -r requirements-dev.txt
~~~

`--fixture` runs without credentials or network requests. Plain search downloads MiniLM. To use a maintained notice mirror, set `NOTICE_URL` to its approved HTTPS catalogue with `id`, `topic`, `text`, `effective`, optional `ends`, and `district` fields. The URL is operator configuration. For a Gemini draft, set `GEMINI_API_KEY` and `ANSWER_MODEL` in `.env` and add `--live-answer`.

## Usage

~~~sh
uv run python -m app.main ask "Can we use a speaker at the Saturday market?" --fixture
uv run python -m app.main ask "Where does the market apply for amplified sound?" --district alder-west --as-of 2026-05-09 --fixture
uv run python -m app.main compare --fixture
uv run python -m pytest -q
~~~

Try April 30 and May 9 to see the office change. The comparison writes traces for the plain, gated, and full routes to `output/compare.json`.
