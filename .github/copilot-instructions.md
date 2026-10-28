# Working in this repository

You are reading a repository for the Microsoft × Premier League *Inside the
Game* hackathon. It is a small, deliberate codebase: a five-agent pipeline that
turns synthetic football events into explainable match intelligence, plus a
web replay, a static export, and an MCP server.

## What this project is

- `itg/generator.py` — a seeded possession-chain simulator. Every club, player,
  venue and event is **synthetic**. There is no real match data anywhere, and
  no third-party API. This is a rule of the hackathon, not an accident.
- `itg/agents/` — the agents: `data_agent` (events → one shared match state),
  `analysis_agent` (xG, momentum, pressure, pass difficulty, xT), `winprob`
  (live win chance + the factual cause of every swing), `story_agent` (the
  recap, per persona and language), `qa_agent` (re-derives every claim).
- `itg/facts.py` — the shared match state and the claim vocabulary. One state,
  one source of truth: if a number is on screen, QA re-derives it from here.
- `itg/pipeline.py` — the orchestrator. QA rejecting sends Story back to the
  grounded template; that retry is the point of the project, so **do not
  remove it** and do not make the pipeline fail closed instead.
- `itg/workflow.py` — the same orchestration as a Microsoft Agent Framework
  graph. Optional dependency; the dependency-free pipeline is the default and
  a test asserts the two agree.
- `itg/mcp.py` — the match state published over MCP (JSON-RPC 2.0 on stdio).
  Hand-rolled on purpose, so it adds nothing to the install path.
- `itg/web/` — the FastAPI app and the replay page.
- `itg/export.py` — builds the static site a judge opens. No server, no key.

## How to run it

```bash
pip install -r requirements.txt
python -m itg.web          # http://127.0.0.1:8000
python -m itg.mcp --demo   # one real MCP exchange, printed
python -m pytest -q        # the suite
python -m itg.export --out _site
```

Python 3.9 or newer. The suite is green on 3.9, 3.12 and 3.14, which is
exactly the CI matrix in `.github/workflows/tests.yml`.

## The rules that hold here

1. **Never add a dependency to `requirements.txt` without a reason written in
   the file.** `tests/test_requirements.py` asserts that every third-party
   import in this repository is declared, and that both HTTP client flavours
   are present — starlette imports `httpx` below 1.0 and prefers `httpx2` from
   1.0, so a judge on one Python or the other needs both. That test exists
   because the suite once failed to collect on a judge's machine.
2. **A claim is only allowed on screen if QA can re-derive it from match
   state.** If you add a number to an overlay card, add the claim that
   produces it to `itg/agents/qa_agent.py` as well.
3. **No real club, player, competition or venue names.** `tests/test_pipeline.py`
   asserts the deny-list stays clean.
4. **No network calls in the default path.** The demo must run with no key, no
   account and no connection. Foundry is opt-in through an environment
   variable and is not what the submission demonstrates.
5. **The pitch, the deck and the repository must agree.** `SUBMISSION.md`,
   `DECK.md` and `README.md` quote each other's numbers, and
   `tests/test_deployment.py` fails if they drift — including if a document
   quotes an exact test count, which moves every time a test is added.

## What not to do

- Do not "fix" a test by weakening the assertion. Several of them look
  pedantic because each one was written after the thing it guards actually
  broke.
- Do not add a number to a document that a test does not check. If it can rot,
  it will.
- Do not claim a deployment that does not exist. `docs/AZURE.md` states in its
  first paragraph that nothing here is deployed on Azure, and the submission
  says the same. Keep them true together.
- Do not regenerate `inside-the-game-deck.pdf` by hand. It is built from
  `DECK.md` by `tools/md2pdf.py`, which writes
  `inside-the-game-deck.manifest.json`; a test compares the deck's hash
  against the manifest and fails if the PDF is stale.

## Where to look first

- The agent trace is the strongest thing here: `itg/pipeline.py` builds it,
  `itg/agents/qa_agent.py` fills in the rejections, and the demo shows a
  rejected claim and its recovery on screen.
- `docs/CALIBRATION.md` explains how the win-chance number was measured and
  what that measurement does and does not establish.
- `SUBMISSION.md` is the copy the entry is made of: the pitch (short and
  long), the description, the testing instructions, and the founder's
  remaining steps.
