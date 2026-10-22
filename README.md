# Inside the Game — explainable match intelligence (synthetic data)

Entry for the Microsoft × Premier League *Inside the Game* hackathon. Every club, player and event here is **synthetic**.

## Run it (no keys, no cloud)
```bash
pip install pytest
python -m itg.pipeline fan        # casual-fan recap
python -m itg.pipeline analyst    # stat-heavy recap
python -m pytest -q
```

## The five stages → four agents
| Stage | Agent | File | Concept to learn |
|---|---|---|---|
| Ingest | Data agent | `itg/agents/data_agent.py` | Streaming events into **shared state** |
| Interpret + Explain | Analysis agent | `itg/agents/analysis_agent.py` | xG, pressure windows, *why* a moment matters |
| Render + Personalize | Story agent | `itg/agents/story_agent.py` | Personas, language, prompt grounding |
| Guardrail | QA agent | `itg/agents/qa_agent.py` | Verifying LLM output against facts; retry/handoff |

`itg/pipeline.py` is the orchestrator. `itg/generator.py` is a seeded possession-chain (Markov) simulator: each pass's
success depends on distance/zone difficulty, shots get a toy xG from distance to goal — so stats look realistic and
are reproducible.

## Model backends (`itg/llm.py`)
1. **Microsoft Foundry** via Microsoft Agent Framework — set `FOUNDRY_PROJECT_ENDPOINT`, run `az login`.
2. Any OpenAI-compatible endpoint (e.g. local Ollama) — `LLM_BASE_URL`.
3. **Offline** template mode — default; tests use it.

If a model call fails, the agent falls back to grounded templates, and the QA agent rejects any recap whose score is wrong.
Copy `.env.example` → `.env`; `.env` is git-ignored. Never commit keys.

License: MIT.

## Win-probability agent (`itg/winprob.py`)
Live home/draw/away probabilities that explain their own swings ("Harbor City win chance 36%→7%, tilted by a goal").
Poisson model on remaining minutes; rate = blend of pre-match strength and observed xG. Fitted on 300 synthetic
matches, tested on 300 held-out ones (`python3 -m itg.winprob backtest`):

| Model | Brier (3-way) | Log-loss |
|---|---|---|
| Win-prob agent | **0.350** | **0.599** |
| Score-only baseline | 0.390 | 0.673 |

Reliability table in `predictions/winprob-backtest.json` (predicted vs actual within ~5 pts per bin).
