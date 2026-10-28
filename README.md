# Mission Winning — explainable match intelligence (synthetic data)

Entry for the Microsoft × Premier League *Inside the Game* hackathon, built by **Mission Winning**. Every club, player, and event in the football pipeline is **synthetic**. Win chance is match intelligence, not a price or a wager.

## Run it (no keys, no cloud)
```bash
pip install -r requirements.txt
python -m itg.web
```
Requires **Python 3.9 or newer** (verified on 3.9.6 and 3.14.8). Open http://127.0.0.1:8000 . The page replays a seeded synthetic match on a pitch at 30× (play, pause, scrub). Overlay cards and the win-chance ribbon read the pipeline JSON. Fan/Analyst, EN/ES/FR, and the favourite-player list re-render the story with the offline templates.

Run the tests with the same install:
```bash
python -m pytest -q     # 37 passed, 10 skipped
```
The 10 skips are the Microsoft Agent Framework graph, which needs the extra install below. `tests/test_requirements.py` pins the install contract: every third-party import in this repository has to be declared in `requirements.txt`, so the two commands above cannot silently drift apart.

The Microsoft Agent Framework graph orchestrator is a separate install, because it pulls in ~70 packages and the default install should stay fast:
```bash
pip install -r requirements-agent-framework.txt
```
Everything runs either way. Without the package, `itg/workflow.py` reports itself unavailable rather than pretending, the dependency-free pipeline is the orchestrator, and the trace records which one ran.

QA recovery demo: http://127.0.0.1:8000/?inject=1 or the "Inject a fabricated claim" switch. The same flag is `GET /api/trace?seed=7&inject=1`. QA rejects the claim, Story falls back to the offline template, and QA accepts that recap. The trace lists Data → Analysis → WinProb → Story → QA with timings.

```bash
python -m itg.pipeline --seed 7 --persona fan --language en
python -m itg.pipeline --seed 7 --persona analyst --language es --favorite Okafor
python -m itg.pipeline fan          # same as persona fan, seed 7, English
python -m pytest -q
```

`--language` accepts `en`, `es`, or `fr` (also English / Spanish / French). `--persona` is `fan` or `analyst`. `--favorite` highlights one player on the team sheet. With no model configured, Story uses offline templates. That path is what the tests run.

The JSON includes `overlays`. Cards with `"type": "win_prob"` are the swings, each with a short reason and the claims QA checked against match state.

## Architecture

```mermaid
flowchart LR
  G["Generator<br/>seeded possession-chain<br/>live event stream"] --> D["Data agent<br/>events → shared MatchState"]
  D --> A["Analysis agent<br/>xG · pass difficulty · pressure surges<br/>momentum · synthetic xT"]
  A --> W["WinProb agent<br/>Poisson win chance<br/>+ a factual 'why it moved'"]
  W --> S["Story agent<br/>persona × language × favourite player"]
  S --> Q["QA agent<br/>fact-check score, reasons,<br/>distances vs MatchState"]
  Q -- "reject → grounded template" --> S
  Q --> O["Overlay JSON (timestamped)<br/>+ web UI"]
  M["Model chain<br/>Foundry (not wired — awaits Azure)<br/>→ OpenAI-compatible (Ollama)<br/>→ offline templates (default)"] -.-> S
```

Every agent reads and writes the **same `MatchState`**, so the QA agent checks a claim against the state the Story agent wrote from. One shared state, not five private copies.

The **model chain always terminates at the offline templates**, which is why the demo runs with no key, no account and no network. A model call that fails falls back to the grounded template; it never invents a value to cover the failure.

## The pipeline
| Stage | Agent | File | What it adds |
|---|---|---|---|
| Ingest | Data agent | `itg/agents/data_agent.py` | Streaming events into shared match state |
| Interpret + Explain | Analysis agent | `itg/agents/analysis_agent.py` | xG, pressure windows, momentum, pass difficulty |
| Interpret | Win-chance agent | `itg/winprob.py` | Live home/draw/away chance and why it moved |
| Render + Personalize | Story agent | `itg/agents/story_agent.py` | Fan vs analyst, EN/ES/FR, favourite player |
| Guardrail | QA agent | `itg/agents/qa_agent.py` | Score, reasons, distances, and wagering language |

`itg/pipeline.py` is the orchestrator. If QA rejects a recap, Story is called again on the offline template only. `python -m itg.web` serves that JSON to the replay page (`itg/web/`).

`itg/generator.py` is a seeded possession-chain simulator. Shots get a toy xG from distance to goal. Carries, a synthetic expected-threat value, per-player speed and distance, and match metadata are added without changing that shot model, so the calibration below still applies. On-ball events also carry a SPADL-shaped descriptor; see `NOTICE`. Clubs play in the fictional Harbor Invitational.

## Model backends (`itg/llm.py`)
1. **Microsoft Foundry** via Microsoft Agent Framework — set `FOUNDRY_PROJECT_ENDPOINT`, run `az login`. Not wired to a project yet; that waits on an Azure account.
2. Any OpenAI-compatible endpoint (for example local Ollama) — `LLM_BASE_URL`.
3. **Offline** templates — the default. Always works with no keys. Tests use this mode.

If a model call fails, the agent falls back to the grounded template. Copy `.env.example` → `.env`. `.env` is git-ignored. Never commit keys.

License: MIT.

## Win-chance agent (`itg/winprob.py`)
Live home/draw/away chances that explain their own swings ("Harbor City FC win chance 39%→8%, tilted to Northgate United by a goal by Vidal; 1 high-xG chance under sustained press (10 pressures)"). Poisson model on remaining minutes; rate = blend of pre-match strength and observed xG. Fitted on 300 synthetic matches, tested on **300 held-out** synthetic matches — each scored at seven time points, so **2,100 scored predictions** (`python3 -m itg.winprob backtest`):

| Model | Brier (3-way) | Log-loss |
|---|---|---|
| Win-chance agent | **0.350** | **0.599** |
| Score-only baseline | 0.390 | 0.673 |

Reliability table in `predictions/winprob-backtest.json` (predicted vs actual within 7 points per bin; the largest gap is 6.8 points, in the 0.7–0.8 bin. The per-bin counts are scored predictions, not matches.) A 40-match smoke check in the tests must stay under a Brier of 0.40.
