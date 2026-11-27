# Match Intelligence — post-hackathon idea plan

## Summary

Turn the synthetic football replay into a **verified post-match story kit** for independent football creators and small editorial desks. An editor selects turning points and exports a short, publishable recap with a source trail for each factual claim. Preserve the original demo. Approve one time-boxed pilot before spending on real data, cloud services, or live delivery.

## Current state

- **A working hackathon prototype, not a production service.** The [README](../README.md), [submission packet](../SUBMISSION.md), [deck](../DECK.md), and [contributor guide](../.github/copilot-instructions.md) describe a keyless synthetic replay with Fan/Analyst views, EN/ES/FR, win-chance explanations, and a visible QA reject → grounded-template recovery path. The [Pages demo](https://snedz.github.io/match-intelligence/) returned the expected public page when fetched; browser interaction and submission status were not verified. The packet records the entry as not submitted when written; the README's newer public link establishes demo availability, not submission. No `AGENTS.md` or standalone spec, plan, or research file was present in this checkout; the packet and deck carry the brief and prior research.
- **Useful components:** `itg/generator.py` → shared MatchState in `itg/facts.py` → `itg/pipeline.py` and `itg/agents/` → `itg/web/`, `itg/export.py`, and stdio tools in `itg/mcp.py`. `itg/workflow.py` and `itg/llm.py` provide optional Agent Framework and model paths. The default is offline. [Azure notes](AZURE.md) describe a planned topology, not a live Foundry or Azure installation. The [calibration write-up](CALIBRATION.md) reports multiclass Brier 0.3504 vs 0.3899 for a score-only baseline across 300 held-out **synthetic** matches; this is not real-football calibration.
- **Quick health, 2026-11-27, main at `88d20bf`:** the checkout was clean and already had full history. The recent commits (Oct 28) were submission polish: demo link, deck rendering, notices, and QA/test documentation. With a 30-second cap per command, `python -m pytest -q` reported `79 passed, 10 skipped in 10.41s` (optional Agent Framework tests); `python -m itg.export --out <temporary-directory>` produced `index.html`, `app.css`, `app.js`, and `data.json`. No cloud path, optional graph, or Docker build was checked.
- **The sibling is an older parallel copy, not a Git descendant in the histories we have.** The full local histories of [Snedz/inside-the-game](https://github.com/Snedz/inside-the-game) (`43c2c23`, Oct 22, 6 commits) and this repo (`88d20bf`, Oct 28, 39 commits) share no commit IDs. At those tips, 14 of 19 shared `itg/` paths were byte-identical, and both roots have the same skeleton commit subject but different IDs. This repo is ahead for football delivery: static export, MCP, optional graph, additional tests, and the public demo assets. The sibling's exclusive paths are its dated hackathon plan, an NHL prediction script, and three NHL fixture/result files. Its old plan also documents a history-safety concern. Keep this repo as the football home; do not merge histories or bring the NHL experiment into it.

## Research findings

| Finding | Implication |
| --- | --- |
| **The gap is evidence handoff, not match stats.** [Opta's definitions](https://theanalyst.com/articles/opta-football-stats-definitions) distinguish modeled chance quality from observed events; commercial [Hudl Statsbomb](https://www.hudl.com/products/statsbomb) already sells granular events, xG, and live delivery. A reliable editor needs to see which events support a sentence and where the language goes beyond the model. | Treat this as a hypothesis to test with independent newsletter/video creators and small editorial desks producing recurring tactical recaps. Compare with their actual workflow: writing from notes, stats pages, and screenshots. Don't promise tactical causality from an event sequence or try to replace a pro data feed. |
| **Fan apps and pro analyst tools already cover the ends of the market.** [FotMob](https://www.fotmob.com/topnews/28453-how-follow-world-cup-fotmob) offers xG, momentum, heat maps, and shot maps; the [US App Store](https://apps.apple.com/us/app/fotmob-soccer-live-scores/id488575683) lists it as free with in-app purchases. [Hudl Wyscout](https://www.hudl.com/products/wyscout/pricing) sells tiered scouting/video/data access and asks prospects to contact sales for Gold and Diamond pricing. | Don't build another scores app or compete on licensed data coverage. Test a free pilot first; ask who would pay, out of what budget, for faster review and reusable evidence. No validated demand or price yet; do not infer either from competitor tiers. |
| **The hackathon is over.** The [official Microsoft × Premier League rules](https://github.com/microsoft/insidethegamehackathon/blob/main/OFFICIAL%20RULES.md) closed submissions Oct 27, 2026 at 11:59 p.m. PT and judging Nov 10; winner announcement was scheduled no later than Nov 20. They required football-realistic synthetic data, the Ingest → Interpret → Explain → Render → Personalize flow, a public GitHub repo, a public demo video under two minutes, and free, unrestricted judge access through judging. Judging criteria were equally weighted. The packet targeted Best Multi-Agent System (distinct roles, handoffs, recovery) plus an overall prize; the Foundry award was a separate category. | Preserve the original synthetic entry and demo. Don't build to a closed judging window, assume a prize or submission, or make Azure/Foundry a pilot dependency. Use a separate pilot path for any later licensed data. |
| **Browser-first is enough.** [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) rule out using Pages to run a commercial SaaS; [WCAG 2.2](https://www.w3.org/TR/WCAG22/) gives a baseline for keyboard operation and controllable moving content. [OBS Browser Source](https://obsproject.com/kb/browser-source) can load a local file or URL if streaming becomes relevant. | Keep the demo on Pages and the pilot offline in a browser: keyboard review/export and no reliance on color alone for QA status. No Android app or Google Play release in scope. Revisit hosting, platform policies, and delivery format only after validation. |

Sources and repository metadata checked 2026-11-27.

## Reuse candidates

Stars are GitHub counts observed during research; activity is the date of the latest commit shown on the default branch, not a support guarantee. No new runtime dependencies for Milestone 1: reuse MatchState, structured claims, the existing QA checks, and the static exporter first.

| Repository | License | Stars | Last activity | Exactly how we'd use it |
| --- | --- | ---: | --- | --- |
| [ML-KULeuven/socceraction](https://github.com/ML-KULeuven/socceraction) | MIT | 831 | 2026-01-07 | Continue using its SPADL documentation as a schema reference for event coordinates and action types, already credited in `NOTICE`. No runtime dependency or reuse of pretrained grids; upstream says active development is limited. |
| [PySport/kloppy](https://github.com/PySport/kloppy) | BSD-3-Clause | 574 | 2026-11-06 | If licensed ingestion is approved, use an optional adapter to normalize one provider's event vocabulary and pitch coordinates before mapping into MatchState. It doesn't confer rights to provider data. |
| [andrewRowlinson/mplsoccer](https://github.com/andrewRowlinson/mplsoccer) | MIT | 556 | 2026-09-14 | If editors need still graphics, render a pitch and shot-map SVG from a verified match packet in an optional Python export tool. Keep Matplotlib out of the core install. |
| [modelcontextprotocol/python-sdk](https://github.com/modelcontextprotocol/python-sdk) | MIT | 24,993 | 2026-11-05 | If newsroom tools need MCP, use the SDK's client in optional interoperability tests against the existing stdio server; don't replace the lean server for the pilot. |
| [hudl/open-data](https://github.com/hudl/open-data) (formerly `statsbomb/open-data`) | [StatsBomb Public Data User Agreement](https://github.com/hudl/open-data/blob/master/LICENSE.pdf); not permissive OSS | 3,854 | 2026-09-07 | Schema reference only for now. The agreement bars commercial exploitation of the data or derived analysis; published research requires attribution and logo per README. No bundled data, extracts, or commercial pilot inputs without separate permission. |
| [obsproject/obs-studio](https://github.com/obsproject/obs-studio) | GPL v2 (**copyleft**) | 80,241 | 2026-11-27 | If customers ask for broadcast, test a standalone exported HTML overlay in OBS Browser Source. No linking, vendoring, or redistribution of OBS code. |

## Options considered

| Direction | Upside | Why choose or defer |
| --- | --- | --- |
| **Keep current direction:** expand the synthetic replay and localized narrative demo | Lowest effort; strong engineering portfolio piece | Preserve it, but more demo features do not establish a frequent user workflow or buyer. Fallback if the pilot shows insufficient demand. |
| **Verified post-match story kit** | Applies current QA and explanation strengths to a repeatable editing task; testable offline before buying data | **Choose.** A specific editor, artifact, and turnaround metric make this cheaper to validate than a live or cloud-first product. |
| **Live broadcast overlay service** | Fits the existing timestamped overlays; potentially larger professional budgets | Defer. Rights, feed latency/corrections, production integration, and uptime/support would be required before the existing synthetic demo could support a real desk. |
| **Merge into `Snedz/inside-the-game`** | One repo instead of two overlapping copies | Don't merge into the older sibling; it would put the newer public football demo and separate history on the wrong side of consolidation. With owner approval, mark the sibling as legacy and point its football readers here without merging or moving its NHL assets. |

## Final idea

Build an **editor-first story kit**, not a live dashboard. The user is the person writing or scripting a post-match breakdown on deadline. Start with English, two synthetic fixtures, and a local browser workflow. Choose up to three turning points, read the explanation and the events that support it, then export a Markdown recap and its JSON evidence manifest. A descriptive reason (e.g., a goal plus a preceding run of high-xG chances) is not proof of causality. Keep model estimates visibly separate from match facts. Exclude unsupported claims from the export and preserve the reason in review.

Use the existing static exporter and match state as the starting point, not a new orchestration layer. Keep the public hackathon demo intact. No live feeds, odds, betting, accounts, payments, new LLM, real-match licensing, or native mobile work in the pilot. Success means a creator can finish a credible draft faster and verify it without asking an engineer.

## Milestones

### Milestone 1 — Offline story-kit pilot (two weeks after owner approval)

**Scope:** Week 1: recruit five creators/editors through the owner, capture their current process, and define the Markdown + JSON evidence contract against MatchState. Week 2: put a minimal offline browser export in their hands and record paired workflow trials. If five testers are not available, report the result as inconclusive; do not treat demos as validation.

**Acceptance criteria**

1. Two distinct seeded matches run locally with no account, API key, new runtime dependency, or network after setup. Existing offline tests and static export still pass; pilot tests exercise both fixtures.
2. A keyboard-only editor can choose one to three turning points, inspect evidence, and export a Markdown recap plus JSON manifest. Every exported factual claim links to supporting event IDs or a recomputable state value, with match/seed and time context; the same fixture and selections produce the same output. QA status is understandable without color.
3. A deliberately altered score or chance count is visibly rejected and absent from the publishable artifact. Tests show the manifest's supported claims resolve against the selected fixture. The recap labels the data synthetic and any probabilities as model estimates.
4. Compare the kit with each tester's manual workflow using comparable synthetic fixtures and the same raw match facts; alternate task order where practical. Record completion time, accuracy (unsupported factual claims), and willingness to repeat. **Continue only if** the median time to a publishable draft is at least 25% lower, no unsupported factual claim reaches the kit exports, and at least 3 of 5 testers would use it for another match if an authorized input were available. Otherwise pause and bring the evidence to the owner.

### Later milestones (conditional)

- **M2 — Rights-cleared publisher pilot:** Secure written access, derived-publication and redistribution permissions for one provider or consenting league before ingesting real matches. Validate metric definitions and win-chance calibration on that domain or omit win chance. Have one design partner try the workflow on multiple recaps and test a paid-pilot offer before buying broader coverage.
- **M3 — Delivery:** Add only the format and integration partners actually request (e.g., SVG stills, CMS payload, or timed HTML overlay). Introduce managed hosting, authentication, and operational commitments only if warranted by paid usage; retain the standalone synthetic demo.

## Risks

- **Synthetic accuracy is not real-world validity.** Even a correct calculation can support an overstated narrative. Separate source facts from estimates; don't claim causation, or carry synthetic calibration into real matches.
- **Permissions are a gating dependency.** Data rights, derived-publication terms, marks, and footage are separate from code licenses. Keep the pilot fictional. Never publish or merge the sibling's history without an owner-led security review; do not import unrelated NHL artifacts.
- **The wedge and willingness to pay are unproven.** A small cohort is directional. Use paired manual tasks and explicit stop criteria rather than assuming the demo's novelty explains demand.
- **Optional infrastructure and integration remain unverified.** Do not promise Foundry, live reliability, browser-source compatibility, or an end-to-end broadcast integration from the baseline checks. Check exact dependency versions/licenses before adopting any optional reuse.

## Open decisions for the owner

1. Can you introduce five independent football creators or small-desk editors for the two-week pilot?
2. Is the initial buyer the creator, an editor commissioning recaps, or another partner? Which publishing workflow should we observe first?
3. If the pilot passes, who can grant us written rights to a first real event feed and its derived recap outputs, and what spend cap should apply?
4. Was the hackathon entry ever submitted, and do you want to mark the sibling repo as legacy while keeping its history private?

## Recommendation

**Build** Milestone 1 only after owner approval and pilot recruitment. Keep `Snedz/match-intelligence` canonical for football and preserve its synthetic demo. Do not merge repositories or invest in data/cloud until the pilot clears its gate; **pause** product development if it does not.
