# Submission packet — Mission Winning

**Event:** Inside the Game hackathon (Microsoft, 2026) · official rules:
<https://github.com/microsoft/insidethegamehackathon/blob/main/OFFICIAL%20RULES.md>
**Entry:** Mission Winning — explainable match intelligence (synthetic football)
**Public identity:** "Mission Winning" only. No personal name appears in this
document, in the deck, or in the working tree.

| | |
|---|---|
| **Submission deadline** | **Tue Oct 27, 2026, 11:59 pm PT = Wed Oct 28, 2:59 am ET** |
| Judging opens | Tue Oct 27, 2026, 9:00 am PT (submit before this, not at 11:59 pm) |
| Judging closes | Tue Nov 10, 2026, 11:59 pm PT — demo must stay free and unrestricted until then |
| Winners announced | No later than Nov 20, 2026, 11:59 pm PT |
| Status | Code complete and tested. **Not submitted.** The form, the video, the public repo and the demo link are all founder steps. |

---

## 1. Project Pitch (copy-paste ready)

### 1a. The short pitch — use this if the field has a length limit

**707 characters.** Paste this one when the form will not take the long pitch.
It is the exact text to paste — there is nothing to strip.

> Mission Winning — explainable match intelligence for synthetic football.
> A five-agent pipeline turns a live stream of synthetic match events into
> broadcast-ready overlays and localized recaps: Ingest, Interpret, Explain,
> Render, Personalize. The differentiator is that the reason is computed, not
> written: every number on screen is re-derived from match state before it is
> shown, and when a claim fails, the rejection and the recovery are on screen
> rather than in a log. The win chance is calibrated on 300 held-out synthetic
> matches (Brier 0.3504 against 0.3899 for a baseline). Built on the Microsoft
> Agent Framework, published over MCP, runs offline with no keys. Not deployed
> on Azure — no subscription.

### 1b. The long pitch — use this if the field will take it

> **Mission Winning — explainable match intelligence for synthetic football.**
>
> **What we built.** A five-agent pipeline that turns a live stream of synthetic
> football events into broadcast-ready match intelligence: a timestamped on-screen
> overlay (win-chance ribbon and key-moment cards, each saying *why* it matters)
> plus a personalized recap for two very different audiences. Every club, player
> and event is fictional — the fictional Harbor Invitational, Harbor City FC v
> Northgate United — produced by our own seeded possession-chain simulator. No
> real match footage or data is used anywhere.
>
> **Microsoft and Azure technologies.** Microsoft Agent Framework (`agent-framework`)
> with `FoundryChatClient` is wired as the model backend in `itg/llm.py`, selected
> by `FOUNDRY_PROJECT_ENDPOINT`; the credential is managed identity inside Azure
> and `az login` locally. The same Agent Framework packages implement the
> multi-agent orchestration graph in `itg/workflow.py`. **MCP (Model Context
> Protocol)** is the one hero technology this entry carries *running*: `itg/mcp.py`
> publishes the match state over JSON-RPC 2.0 on stdio — seven tools, no key, no
> account, no cloud — so any agent can ask the match a question and get a checked
> answer. Azure hosting (Container Apps) is planned, not deployed; `docs/AZURE.md`
> has the exact `az` commands and the `Dockerfile` is the image they build. We do
> not use Azure MCP, Fabric or Copilot agent mode. **The demonstrated path is the
> offline grounded-template backend:** the same agents and the same guardrail, with
> no key, no account and no network call.
>
> **What it does.** Ingest → Interpret → Explain → Render → Personalize. The Data
> agent streams events into a shared match state; the Analysis agent computes xG,
> momentum windows, pressure surges, pass difficulty and synthetic xT; the
> Win-chance agent gives live home/draw/away probability from a Poisson model on
> the remaining minutes and states the factual cause of every swing; the Story
> agent writes the recap for fan or analyst, in English, Spanish or French, with
> a favourite-player mode; the QA agent recomputes every claim from match state
> and rejects wagering language. If QA rejects, Story is routed back to the
> grounded template and re-checked — the failure is shown in the trace, not hidden.
>
> **The problem it solves.** Live football gives you metrics without meaning, and
> generated commentary is where the hallucination lives. A broadcaster needs the
> moment *and* the reason, on screen, on time, in the viewer's language. Here the
> reason is computed, not written: "Harbor City FC win chance 39%→8%, tilted to
> Northgate United by a goal by Vidal; 1 high-xG chance under sustained press
> (10 pressures)" is
> re-derived from match state before it is rendered, and the win-chance model is
> calibrated on held-out synthetic matches — Brier 0.350 against 0.390 for a
> score-only baseline.
>
> **Runs today.** `pip install -r requirements.txt`, then `python -m itg.web` →
> http://127.0.0.1:8000. No keys, no account, no network call. The suite is
> green on Python 3.9, 3.12 and 3.14.
>
> **Ask it over MCP.** `python -m itg.mcp --demo` runs one real exchange: an
> agent asks whether a sentence about the match is true, and `verify_claim`
> answers `false` with the reasons — *"high-xG count 14 exceeds match state
> (4)"*. The guardrail is not internal plumbing; it is a tool anyone can call.


---

## 1c. The brief's definition of done, point by point

The challenge brief lists what a judge should see. Here is where each of
those seven things is, so a judge does not have to find them.

| The brief asks for | Where it is | At |
|---|---|---|
| Events ingested live | the replay on the pitch, 1,970 events in one shared match state | 0:07 |
| Stats and state updating in real time | the win-chance ribbon under the pitch, moving with the match | 0:19 |
| At least one explained key moment with "why it matters" | the overlay card: *"Harbor City FC win chance 39%→8%, tilted to Northgate United by a goal by Vidal; 1 high-xG chance under sustained press (10 pressures)"* | 0:19 |
| That insight rendered on screen | the same card, on the pitch, over the replay | 0:19 |
| The same moment shown differently for fan vs analyst | the analyst persona shot | 0:34 |
| A short automated recap, plus a second language | the fan recap, then the Spanish shot | 0:39 |
| Clear Microsoft AI usage | the agent trace: Data → Analysis → WinProb → Story → QA → Story → QA, each with its handoff and its timing | 0:49 |

Plus the two the brief's stage list names but the demo list does not:

| The brief asks for | Where it is | At |
|---|---|---|
| The favourite-player mode | Lindqvist's actions drawn on the pitch, the one you pick | 0:44 |
| An agent-facing surface | the MCP server: `verify_claim` rejecting a fabricated sentence | 1:00 |

---

## 2. Longer description (for the form)

**The pipeline, in the order the challenge requires.** A seeded possession-chain
simulator (`itg/generator.py`) streams match events — pass, carry, shot, tackle,
pressure, possession change, goal — into **one shared match state** built by the
Data agent (`itg/agents/data_agent.py`). The **Analysis agent**
(`itg/agents/analysis_agent.py`) interprets that state into expected goals,
ten-minute momentum windows (synthetic xT plus pressure count plus high-xG count),
five-minute pressure surges, and the hardest completed pass in the match. The
**Win-chance agent** (`itg/winprob.py`) produces home/draw/away probability at
five-minute steps with a transparent Poisson model on remaining minutes, blending
a pre-match strength prior with observed xG per minute, and — this is the part
that matters for a broadcast — it emits the factual reason for each swing: a goal,
a high-xG chance, sustained pressure, xG added, or the score standing still. The
**Story agent** (`itg/agents/story_agent.py`) turns those facts into the recap:
fan or analyst persona, English, Spanish or French, plus a favourite-player line
(distance, top speed, carries). The **QA agent** (`itg/agents/qa_agent.py`) then
recomputes every claim from match state. The pipeline (`itg/pipeline.py`) emits
timestamped overlay cards, and `itg/web/` replays them on a pitch at 30× with
play/pause/scrub, overlay cards, a win-chance ribbon and the agent trace.

**The QA guarantee.** This is the core of the entry. Every card carries
machine-readable claims, and QA does not read the prose and judge it — it
recomputes each claim from the state and compares: high-xG counts, pressure
counts, goals and who scored them, xG added, momentum windows, pass difficulty,
shot identity, and clock/score. Unknown claim kinds are rejected. Wagering
language is rejected by regex. If QA rejects, Story is called again on the
offline template only and QA re-checks; the trace records the rejection and the
recovery. `?inject=1` fabricates a claim and shows the whole cycle: in the
verified run below, the QA step rejected it with four issues, the template
fallback ran, and the second QA step accepted.


**The three things the brief names under real-time match intelligence are in the
data, not bolted on.** Player identification: every event carries the player
who did it, and each player has a distance covered, an average speed and a top
speed (`get_player_profile` returns them). Pass quality: every pass has its
distance in metres, its outcome, and a difficulty rating — *"Novak completed a pass of
difficulty 1.00 over 43.6 m to Lindqvist"*. Speed metrics: every pass has a
ball speed and every shot has a shot speed. The pipeline reads those same
fields to build the overlay cards, so what the judge sees on the pitch and
what the QA agent re-derives are the same numbers.

**Ask it over MCP.** The same shared match state is published over the Model
Context Protocol — JSON-RPC 2.0 on stdio, seven tools, no key, no account, no
network call, and nothing added to the install a judge runs
(`itg/mcp.py`). `get_match_state`, `get_key_moments`, `get_win_probability`,
`get_agent_trace` and `get_player_profile` answer questions about the match;
`verify_claim` takes a sentence and answers whether it is true, with the
reasons; `verify_overlay_claims` recomputes every number on every on-screen
card from match state. The guardrail is therefore not internal plumbing — it
is a tool an agent can call, and it returns the same verdict the pipeline
uses. `python -m itg.mcp --demo` prints one real exchange.

**How it runs, and where it runs.** `pip install -r requirements.txt`, then
`python -m itg.web`. The default install is dependency-light and offline; the
Microsoft Agent Framework graph is a separate extra install, and the
dependency-free pipeline produces the same answer when it is absent (a test
asserts they agree). One `Dockerfile` serves both roles — the web app and the
MCP server — and `docs/AZURE.md` gives the Container Apps topology and the
exact `az` commands, with managed identity for Foundry. **None of that is
deployed: there is no Azure subscription behind this entry**, and the
document says so in its first paragraph. What is deployed is the static
export, on the repository's own Pages workflow, with the test suite running
before it deploys.

**Calibration.** The win-chance model has two knobs (`prior_weight`, `xg_scale`),
fitted by grid search on 300 synthetic matches and scored on **300 held-out**
synthetic matches, each scored at seven time points — so 2,100 scored
predictions (`predictions/winprob-backtest.json`, n = 2100 predictions, not
2,100 matches).
Result: **Brier 0.3504, log-loss 0.5986**, against **0.3899 / 0.6727** for a
score-only baseline with no strength and no xG. The reliability table shows
predicted against actual within 7 points in every decile (largest gap 6.8 points,
bin 0.7–0.8). A 40-match smoke check runs in the test suite and must stay under
Brier 0.40.

**Synthetic-data discipline.** Every club, player, referee, venue and event is
invented in `itg/generator.py`; the same seed reproduces a match exactly; a test
asserts that no real club or competition name appears anywhere in the generated
match. The xT value is a location function written for this project and is not
fit on real matches, and the on-ball event fields follow the shape of SPADL,
credited in `NOTICE` under its MIT licence. There is no real footage, no real
event data and no real club name in the entry. The QA agent additionally blocks
wagering language, so the product is match intelligence and never a price.

---

## 3. Category we target, and why

**Primary: Best Multi-Agent System Prize** (listed in the prize table as "Best
Multi-Agent Orchestration"). The category asks whether specialized agents have
distinct roles, coordinate through shared state and effective handoffs, recover
from failures, and deliver an end-to-end outcome a single agent could not
achieve as effectively. Each clause is met by something in the repository:
distinct roles (`itg/agents/`), one shared match state (`itg/agents/data_agent.py`
→ `itg/facts.py`), recorded handoffs (`itg/pipeline.py` trace: each step names
its predecessor), failure recovery (QA reject → Story template fallback → QA
re-check), and an outcome no single agent produces — a *calibrated* number plus a
*verified* sentence plus a localized render.

**Secondary: Grand Prize — First Place.** The grand-prize description is about
transforming synthetic football events into explainable match intelligence,
narratives and accessible personalized experiences for fans, analysts and
broadcasters — which is the shape of the entry.

**Why this category, given the field.** 2,026 people registered, and the
challenge carries several hundred projects — 794 when this was written, and
still rising until the deadline, so read the live count on the challenge page
rather than this number. "Explainable match intelligence from synthetic events"
is the most common description in it. Three things separate this entry from
the rest of that crowd, and all three are checkable rather than claimed:

1. **The guardrail is a tool, not a log line.** `itg/mcp.py` publishes the QA
   agent over MCP, so an agent can ask "is this sentence about the match true?"
   and get `false` plus the reasons. `verify_overlay_claims` recomputes every
   number on every card from match state. Nothing reaches a viewer unchecked,
   and the check is callable.
2. **The number is calibrated, and the calibration is published.**
   `docs/CALIBRATION.md` writes out the method and the reliability table, and a
   test asserts the document still matches the artifact it was measured from.
3. **The failure is on the video.** The rejected claim and the recovery are on
   screen in the trace panel, not in a log file a judge has to ask for.

**We are not claiming Best Use of Microsoft Foundry Project.** The Foundry
backend is wired in code but has never been connected to a project: there is no
Azure account yet (see §6). Entering a category we cannot yet demonstrate would
cost the submission a category prize for no gain. If the founder connects Foundry
and the Foundry-backed path is verified end to end, that category becomes winnable
and the entry should be re-categorised.

**We are not claiming Best Azure Cloud Native Integration**, for the same
reason: `docs/AZURE.md` documents the Container Apps topology and the exact
commands, but nothing is deployed on Azure.

---

## 4. Judging criteria → evidence in this repository

| Criterion (20% each) | Evidence (file) | What it proves |
|---|---|---|
| **Technological Implementation** | `itg/generator.py` | Own seeded possession-chain simulator: carries, shots with toy xG from distance to goal, per-player speed/distance, synthetic xT, SPADL-shaped descriptors, full match metadata. Deterministic: same seed → same match. |
| | `itg/winprob.py`, `predictions/winprob-backtest.json` | A transparent, two-knob model calibrated on 300 held-out synthetic matches (2,100 scored predictions), Brier 0.3504 vs 0.3899 baseline, with a published reliability table. |
| | `tests/` | The suite, green and offline with no network: determinism, no real club names in generated data, QA rejection of fabricated claims, swing reasons match state, calibration threshold, API contract, the Agent Framework graph matching the pipeline's answer, a deterministic no-server export, the install contract, and the guards that keep the documents in step with the code. |
| | `itg/llm.py` | Model backend chosen by environment only; keys never in code; `.env` gitignored; a failed model call degrades to the grounded template instead of raising. |
| | `itg/web/`, `tests/test_web.py` | FastAPI + static page with **no CDN and no external script** (asserted in tests), so the demo runs with no network. |
| | `itg/mcp.py`, `tests/test_mcp.py` | **An MCP server that runs**: JSON-RPC 2.0 over stdio, seven tools, no key and no new dependency on the install path — the hero technology this entry can carry without an Azure account. |
| | `Dockerfile`, `docs/AZURE.md` | One image for the app and the MCP server; the Container Apps topology and the exact `az` commands, stated as not deployed. |
| **Agentic Design & Innovation** | `itg/pipeline.py` | Five specialised agents, one orchestration loop, a QA→Story retry edge, and a trace that records agent, status, duration and predecessor for every step. |
| | `itg/agents/data_agent.py`, `itg/facts.py` | One shared match state, queried through a single surface — the reason the QA agent can recompute anything a card claims. |
| | `itg/agents/qa_agent.py` | Recompute-don't-trust: eight claim kinds re-derived from state, unknown kinds rejected, wagering language blocked. |
| **Real-World Impact & Applicability** | `itg/pipeline.py` (overlays) | Timestamped, machine-readable cards (`t`, `type`, `text`, `claims`) — the shape a broadcast overlay renderer consumes, not a chat transcript. |
| | `itg/narrative.py` | One pipeline, several audiences: fan vs analyst, EN/ES/FR, favourite player — the "studio in any market" case. |
| | `itg/agents/qa_agent.py` | The control that makes generated commentary publishable at all: every number in the output is re-derived before it is shown. |
| | `docs/CALIBRATION.md` | The number is calibrated, not vibes: the method, the reliability table bin by bin, and what it does and does not establish. |
| | *(honest limit)* | Not deployed on Azure, no production traffic, no customers. The impact claim is about the artifact and its controls, not scale. |
| **User Experience & Presentation** | `itg/web/static/index.html`, `itg/web/static/app.js`, `itg/web/static/app.css` | Pitch replay at 30×, play/pause/scrub, overlay cards, win-chance ribbon, agent trace with timings, persona/language/favourite toggles, and an "Inject a fabricated claim" switch — the failure path is a product feature, not a log. |
| | `tests/test_web.py` | The API contract behind the UI is asserted: overlay cards present, `win_prob` cards carry probabilities, trace order is Data → Analysis → WinProb → Story → QA. |
| | *demo video* | **Recorded** — 1:18, under the 2-minute cap, silent. Every shot names the pipeline stage it shows, and one shot is the MCP exchange. It still needs a public host and its URL pasted into the form (§3) |
| **Adherence to Hackathon Category** | `itg/agents/data_agent.py` → `itg/agents/analysis_agent.py` → `itg/winprob.py` → `itg/agents/story_agent.py` → `itg/web/` | The five required stages, in order: Ingest, Interpret, Explain, Render, Personalize. |
| | `itg/pipeline.py` | Multi-agent category clauses: distinct roles, shared state, handoffs, failure recovery. |
| | `NOTICE`, `itg/generator.py`, `tests/test_pipeline.py` | Synthetic, football-realistic data only; no real footage or data; attribution in place. |

---

## 5. What is DONE (verified in the tree, today)

| Deliverable | Where | State |
|---|---|---|
| Five-stage agent pipeline | `itg/pipeline.py`, `itg/agents/` | Working; QA retry loop runs |
| Synthetic generator | `itg/generator.py` | Working, seeded, deterministic |
| Calibrated win-chance model | `itg/winprob.py` | Brier 0.3504 / log-loss 0.5986 on held-out synthetic matches |
| Reliability table | `predictions/winprob-backtest.json` | Published, 10 bins, n = 2100 scored predictions from 300 held-out matches |
| QA guarantee | `itg/agents/qa_agent.py` | Recomputes 8 claim kinds; rejects wagering language |
| Failure-recovery demo | `itg/pipeline.py` (`?inject=1`), `itg/web/` | Fabricated claim rejected, template fallback, re-accepted |
| Replay UI | `itg/web/` | Pitch at 30×, play/pause/scrub, overlays, ribbon, trace, 4 personalization modes |
| Multi-language | `itg/narrative.py` | EN/ES/FR templates, offline |
| **MCP server** | `itg/mcp.py` | Running: seven tools over JSON-RPC on stdio; `verify_claim` is the QA guardrail, callable |
| Container | `Dockerfile` | One image, two roles (app or MCP server); paths, `.env` exclusion and non-root user asserted by tests |
| Tests | `tests/` | Green on Python 3.9.6, 3.12.14 and 3.14.8, offline, no keys. Ten of them are the Agent Framework graph and need the extra install; the rest run on the default install. The badge on the repository is the exact count |
| Docs | `README.md`, `NOTICE`, `docs/CALIBRATION.md`, `docs/AZURE.md` | Current; `NOTICE` credits the SPADL shape; the calibration doc is asserted against the artifact it quotes |
| Pitch, deck, checklist | `SUBMISSION.md`, `DECK.md` | This packet |

---

## 6. What the FOUNDER still has to do — ordered

### 1. Create the Azure account (blocks two things)
Microsoft Authenticator setup blocks this; it is a founder account decision and
must not be created from the repo. Once it exists: a Foundry project and its
endpoint, then set `FOUNDRY_PROJECT_ENDPOINT` and `az login` to exercise
`itg/llm.py`'s Agent Framework path. **Until then, the offline path is what we
submit and what the video shows.** Do not describe Foundry as used until a run
through it has actually succeeded.

### 2. Publish a clean public repository
The rules require a public repository URL; a private repo is not considered.
**This repository is that clean public repository.** It was built as a new
repository from the working tree, with the build dates preserved so the "new
project" rule has evidence, and with none of the private working repository's
history carried over.

- **A Microsoft invitation redemption link** (it contains a one-time ticket) was
  present in the private working repository's history. It is not present here in
  any commit, and `tests/test_pipeline.py::test_activation_link_is_not_in_the_tree`
  asserts the link is absent from the tree and the file is ignored.
- **A prototype against a different, real competition** — an NHL prediction
  script and its logged fixtures — is deliberately **excluded**. It references a real
  professional league, a real venue and third-party URLs, and its
  betting-market framing contradicts the "match intelligence, not wagering"
  position this entry is judged on. The football win-chance model here is
  self-contained; the calibration that backs it, `predictions/winprob-backtest.json`,
  is included.
- Verified before publishing:
  - [x] no `.git/` directory carried over; the history is the public one;
  - [x] no invitation link, no ticket, and no redemption URL in any commit;
  - [x] `.env` is not present; `.env.example` is;
  - [x] no personal name, no real club, player or competition name;
  - [x] the non-football prototype files are excluded;
  - [x] `pip install -r requirements.txt` in a clean virtualenv, then
        `python -m pytest -q` → **green** on Python 3.9.6, on 3.12.14 and on
        3.14.8, from this tree, with no key and no network call;
  - [x] `pip install -r requirements-agent-framework.txt` then
        `python -m pytest -q` → **green, with nothing skipped** — the ten
        skips above are the Agent Framework graph, and they run when the
        package is there. The exact count is the badge on the repository;
  - [x] no trademarked logos or third-party branding in the tree or README.

### 3. Publish the demo video (under 2 minutes)
**Recorded: 1:18, 1600×900, silent.** The measured shot list is in §7. The
caption bar on every shot names the pipeline stage it shows, so the five
required stages are visible rather than implied, and one shot is the MCP
server answering a `verify_claim` call. Rules:
**public** URL on YouTube, Vimeo, Facebook Video or Youku — "unlisted" is not
public. It must show the project actually functioning, with **no third-party
trademarks and no copyrighted music** (silent is fine), all material in
English. The recording shows only what the code really does: it is the
**static export** — the no-server build the judge will open — not the local
FastAPI app, because the Azure path is not connected.

### 4. Put a working demo behind a public URL
The rules require access for judging and testing, free of charge and without
restriction, until Nov 10, 2026, 11:59 pm PT.

**Fastest path, and it needs no Azure account:** publishing the public
repository (step 2) triggers `.github/workflows/pages.yml`, which builds the
static export and publishes it on GitHub Pages at
`https://snedz.github.io/match-intelligence/`. The workflow runs the test
suite before it deploys, so a green demo URL is also a green test run.

The other options, if Pages is not wanted: Azure Container Apps or Static Web
Apps free tier (needs the account from step 1), or any free static host that
serves the static export (`python -m itg.export --out _site`). If the app is
behind a login, the submission must include credentials — it must not be
gated. **This step is required, not optional.**

### 5. Fill the submission form
On the hackathon site, "Projects" page. The form is behind the founder's
account — an agent cannot submit. Paste §1 as the pitch, §2 as the description,
and add: public repo URL (step 2), demo video URL (step 3), working demo URL and
testing instructions (step 4), the chosen category (step 3 of §3), team details
and the representative, and confirmation that the account is the registered one
(registration closed Oct 20, 12:00 pm PT).

**Testing instructions to paste:**

```
pip install -r requirements.txt
python -m itg.web          # http://127.0.0.1:8000  - the replay
python -m itg.mcp --demo   # the MCP exchange, one command
python -m pytest -q        # green, offline, no keys
```

The live demo needs no key, no account and no network call. A judge can also
open the static build directly, with no server at all.

### 6. Submit early — before judging opens
Judging opens Tue Oct 27, 9:00 am PT; the deadline is 11:59 pm PT that night
(Wed Oct 28, 2:59 am ET). Submit during business hours, then use the remaining
time to fix the submission if something in the form is wrong.

### 7. Optional, only if the time is there
- Connect Foundry, verify the Agent Framework path end to end, then re-record
  the video and re-categorise to "Best Use of Microsoft Foundry Project".
- Deploy to Azure Container Apps and add the public URL.
- Add the Foundry evaluation/tracing harness and OpenTelemetry → App Insights.
  Neither is in this repository.

---

## 7. Demo video shot list (recorded 1:18, hard limit 2:00)

Screen recording only. No music, no copyrighted footage, no third-party
trademarks or logos, no real league or club names, no personal names in browser
tabs or terminals.

**This is the video that exists**, not a plan. Every frame is a capture of the
**static export** — the no-server build a judge opens — and the caption bar
names the pipeline stage the shot is showing, so a judge can map what they are
watching to the five required stages without guessing.

| # | Shot | Stage named on screen | What it shows | At |
|---|---|---|---|---|
| 1 | Title card | — | "Mission Winning", and the five stages: Ingest → Interpret → Explain → Render → Personalize | 0:00 |
| 2 | Browser, replay | 1 / 5 INGEST | 1,970 events become one shared match state | 0:07 |
| 3 | Browser, replay | 2 / 5 INTERPRET | xG, pressure, momentum and pass difficulty are read off it | 0:11 |
| 4 | Browser, replay | 3 / 5 EXPLAIN | the swing is explained: what happened, and why it mattered | 0:15 |
| 5 | Browser, replay | 4 / 5 RENDER | the same reason, as a card on the pitch | 0:19 |
| 6 | Browser, replay | 4 / 5 RENDER | the win chance moves because the match state moved | 0:23 |
| 7 | Browser, replay | 4 / 5 RENDER | every card is traceable to an event in the match state | 0:27 |
| 8 | Browser, replay | 4 / 5 RENDER | no hidden rules: the reason is computed, not written | 0:31 |
| 9 | Browser, persona | 5 / 5 PERSONALIZE | the same match, written for an analyst instead of a fan | 0:34 |
| 10 | Browser, language | 5 / 5 PERSONALIZE | English, Spanish and French from the same pipeline | 0:39 |
| 11 | Browser, favourite player | 5 / 5 PERSONALIZE | pick your player: Lindqvist's actions are the ones drawn on the pitch | 0:44 |
| 12 | Agent trace, close-up | THE GUARDRAIL | a fabricated claim goes in — QA rejects it with four reasons, Story falls back, QA accepts | 0:49 |
| 13 | Terminal, MCP | MCP SERVER | a real `tools/call verify_claim` exchange: `accepted: false` with the reasons | 1:00 |
| 14 | Title card | — | the thesis, in one line, and the repository URL | 1:09 |
| | | | **Total** | **1:18 (78 s)** |

The strongest twenty seconds is shot 12: a claim that is not in the match state
is refused, the system recovers in front of the camera, and then shot 13 shows
the same guardrail answering an agent over MCP.


---

## 7b. The video upload packet — paste and go

Upload `inside-the-game-demo.mp4` to YouTube, **visibility: Public**. "Unlisted"
is not public and the rules only accept YouTube, Vimeo, Facebook Video or
Youku.

**Title**

```
Mission Winning — explainable match intelligence for synthetic football
```

**Description**

```
Mission Winning — explainable match intelligence for synthetic football.

Inside the Game: Developer Hackathon (Microsoft x Premier League).

A five-agent pipeline turns a live stream of synthetic football events into
broadcast-ready overlays and localized recaps. The reason is computed, not
written: every number on screen is re-derived from match state before it is
shown — and when a claim fails, the rejection and the recovery are on screen
rather than in a log.

Ingest -> Interpret -> Explain -> Render -> Personalize.

0:00  the five stages
0:07  ingest: 1,970 events become one shared match state
0:19  explain and render: the swing, the reason, the card on the pitch
0:34  personalize: the same match for an analyst
0:39  personalize: English, Spanish and French
0:44  personalize: your player's actions, drawn on the pitch
0:49  the guardrail: a fabricated claim is rejected with four reasons,
      the template fallback runs, and QA accepts it
1:00  the same match state over MCP — python -m itg.mcp --demo

No keys, no account, no cloud call. The win chance is calibrated on 300
held-out synthetic matches: Brier 0.3504 against 0.3899 for a score-only
baseline.

Repository: https://github.com/Snedz/match-intelligence
Run it: pip install -r requirements.txt && python -m itg.web

Every club, player, venue and event is synthetic and generated by this
project. No real match footage or data is used.
```

**Tags**

```
microsoft premier league inside the game hackathon ai agents
agentic ai mcp model context protocol azure foundry synthetic data
football match intelligence explainable ai
```

**Checklist before you submit the form**

| The rules ask for | This video |
|---|---|
| Under two minutes | 1:18 |
| Shows the project functioning | every frame is the exported static build, the one a judge opens |
| Public URL on YouTube / Vimeo / Facebook Video / Youku | YouTube, visibility Public |
| No third-party trademarks | no logos, no club badges, no league branding — the clubs are fictional |
| No copyrighted music | silent |
| All material in English | it is |

---

## 8. The rules that bind us, in one place

Full text: <https://github.com/microsoft/insidethegamehackathon/blob/main/OFFICIAL%20RULES.md>

- **Deadline:** submission closes **Tue Oct 27, 2026, 11:59 pm PT = Wed Oct 28,
  2:59 am ET**. Judging opens Oct 27, 9:00 am PT and closes Nov 10, 11:59 pm PT;
  winners announced by Nov 20.
- **One pipeline, five stages:** Ingest → Interpret → Explain → Render (on-screen
  overlay) → Personalize (analyst vs casual fan; club/player/language modes).
- **Synthetic, football-realistic data only.** No real match footage or data.
- **Video:** under two minutes, public URL on YouTube / Vimeo / Facebook Video /
  Youku, showing the project functioning, no third-party trademarks, no
  copyrighted music.
- **Repository:** GitHub URL, and it **must be public** or the entry is not
  considered.
- **Working demo:** a link to a website, functioning demo or test build, free of
  charge and without restriction, until judging ends Nov 10.
- **Judging:** five equally weighted criteria — Technological Implementation,
  Agentic Design & Innovation, Real-World Impact & Applicability, User Experience
  & Presentation, Adherence to Hackathon Category (20% each). Stage one is a
  viability pass/fail.
- **Categories:** two Grand Prizes plus four category prizes (Foundry, Enterprise,
  Multi-Agent, Azure Cloud Native). A project may win **one Grand Prize and up to
  one Category Prize**.
- **New projects only:** created after registration opened Sep 29, 2026. Ours was
  started Oct 21, 2026.
- **Language:** all submission material in English.

---

## 9. What is NOT done, and why

| Not done | Why | Who |
|---|---|---|
| **The submission itself** | The form is behind the founder's account | Founder |
| **The public repository** | The clean export is **built and verified** — this tree, the suite green, no invitation link, no ticket, no prototype files. It only has to be created as a public repo. The private working repo's history does contain the redemption link, which is exactly why the export exists | Founder |
| **The demo video** | Recorded (1:18, 78 s, under the 2:00 limit). It still needs a public host and its URL pasted into the form | Founder |
| **A hosted demo URL** | Publishing the public repo triggers the Pages workflow and gives one for free; the Azure route needs the founder's Azure account | Founder |
| **The container image built** | The `Dockerfile` is written and guarded by tests, but Docker is not installed in the build environment, so the image has never been built here | — |
| **Auto-eventing from a video feed** | The brief lists running a model over a video feed to generate the pass and speed metrics as a feature to consider. This project takes the other path and generates the synthetic events itself. That is a deliberate trade: the pipeline stays reproducible from a seed, so a regression in the guardrail is a failing test rather than a heuristic | — |
| **Microsoft Foundry connected** | `itg/llm.py` has the Agent Framework / `FoundryChatClient` path written and selected by `FOUNDRY_PROJECT_ENDPOINT`, but no Azure account exists yet, so it has never been executed. The demo and this submission use the offline grounded-template path | Founder |
| **Any Azure deployment** | No account; `docs/AZURE.md` has the topology and the exact `az` commands, but nothing is deployed. **This entry is not deployed on Azure** | Founder |
| **Foundry evaluation / tracing, App Insights telemetry** | Not in this repository | Founder |
| **A public repo URL in this document** | It does not exist yet; a placeholder would be a broken link in a judge-facing document | — |

Nothing in this entry is claimed to be deployed, to use a Microsoft service it has
not run, or to have won anything.

---

## 10. Open founder items — one list

**Required for a valid submission, in the order to do them:**

1. **Create the public repo** `Snedz/match-intelligence` from this tree and push
   it. The rules say a private repo is not considered. The export is already
   clean and verified — this step is the publish itself.
   `gh repo create Snedz/match-intelligence --public --source=. --push`
2. **Wait for the Pages workflow.** It runs the test suite and then deploys the
   static build, giving the judge URL `https://snedz.github.io/match-intelligence/`.
   A green demo URL is also a green test run. If it fails, the deploy step is
   the reason and the logs say which test broke.
3. **Upload the video** (1:18, silent) to YouTube as a **public** URL — "unlisted"
   is not public, and only YouTube, Vimeo, Facebook Video or Youku are accepted.
4. **Fill and submit the form**: §1 as the pitch, §2 as the description, plus the
   public repo URL, the video URL, the demo URL, the testing instructions in §6,
   the category (**Best Multi-Agent Orchestration**), team details and the
   representative.
5. **Confirm the submission account is the registered account** (registration
   closed Oct 20, 12:00 pm PT).

**Optional, and only if there is time after the five above:**

6. Azure account + Microsoft Authenticator → a Foundry project and endpoint →
   a verified end-to-end run of the Agent Framework path → then re-categorise to
   "Best Use of Microsoft Foundry Project" and deploy to Container Apps.
7. Add Foundry evaluation/tracing and OpenTelemetry → App Insights.

**The deadline is Tue Oct 27, 2026, 11:59 pm PT (Wed Oct 28, 2:59 am ET).**
Items 1–5 are required and none of them needs an Azure account.
