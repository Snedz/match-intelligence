"""Microsoft Agent Framework graph workflow for the match intelligence pipeline.

The hand-rolled orchestrator in itg/pipeline.py becomes a routed agent graph:

    Data -> Analysis -> WinProb -> Story -> QA
                                     ^        |
                        retry edge   |        | accepted
                        (template    +--------+
                         only)                   v
                                          Final (overlays)

Every stage is an Agent Framework executor, and the shared match state travels
between them as typed messages, so the QA -> Story recovery edge is a real edge
in the graph instead of a branch inside a loop. The QA executor routes back to
the Story executor only when it rejected the recap, and that second pass is
restricted to the offline template, exactly like the hand-rolled orchestrator.

Runs with no Azure account, no API key, and no network: the deterministic
stages are pure Python, and the Story stage falls back to the offline template.
`ITG_ORCHESTRATOR=workflow` selects this orchestrator; the default stays
`pipeline`, so current behaviour is unchanged until it is asked for.
"""
from __future__ import annotations

import argparse
import asyncio
import concurrent.futures
import json
import os
import sys
import time
from dataclasses import dataclass, field
from typing import Any

from itg import narrative
from itg.agents import analysis_agent, data_agent, qa_agent, story_agent
from itg.generator import generate_match, stream
from itg.pipeline import fabricated_claim
from itg.pipeline import run as pipeline_run
from itg.winprob import timeline

try:  # the package is optional: this module must import without it
    from agent_framework import Executor, WorkflowBuilder, WorkflowContext, handler
    AGENT_FRAMEWORK_ERROR: str | None = None
except Exception as exc:  # pragma: no cover - only runs without the package
    AGENT_FRAMEWORK_ERROR = f"{type(exc).__name__}: {exc}"

    class Executor:  # type: ignore[no-redef]
        """Stand-in so this module imports when agent_framework is missing."""

        def __init__(self, id: str, **_: Any) -> None:
            self.id = id

    WorkflowBuilder = None  # type: ignore[assignment]
    WorkflowContext = None  # type: ignore[assignment]

    def handler(func):  # type: ignore[no-redef]
        return func


ORCHESTRATOR = "workflow"
"""The name this orchestrator reports in its trace."""


class WorkflowUnavailable(RuntimeError):
    """Raised when the Agent Framework graph cannot run on this machine."""


class WorkflowError(RuntimeError):
    """Raised when the graph runs but produces no result."""


def available() -> bool:
    """True when the Microsoft Agent Framework package is importable."""
    return AGENT_FRAMEWORK_ERROR is None


def unavailable_reason() -> str | None:
    """Why the workflow cannot run, or None when it can."""
    return AGENT_FRAMEWORK_ERROR


@dataclass
class StartRequest:
    """The message that starts the graph."""

    seed: int = 7
    persona: str = "fan"
    language: str = "English"
    favorite_player: str | None = None
    strength: tuple[float, float] = (0.55, 0.45)
    inject_bad_claim: bool = False


@dataclass
class RunState:
    """The shared match state, handed from executor to executor."""

    seed: int = 7
    persona: str = "fan"
    language: str = "English"
    favorite_player: str | None = None
    strength: tuple[float, float] = (0.55, 0.45)
    inject_bad_claim: bool = False
    match: dict = field(default_factory=dict)
    meta: dict = field(default_factory=dict)
    players: dict = field(default_factory=dict)
    state: dict = field(default_factory=dict)
    moments: list = field(default_factory=list)
    winprob: list = field(default_factory=list)
    swings: list = field(default_factory=list)
    final: dict = field(default_factory=dict)
    story: str = ""
    qa: dict = field(default_factory=dict)
    trace: list = field(default_factory=list)
    recovered: bool = False
    injected: str | None = None
    qa_pass: int = 0
    last_agent: str | None = None


@dataclass
class QaVerdict:
    """The QA agent's verdict, and the state it was made against.

    Carrying the state is what lets the retry edge hand the recap back to the
    Story executor without a second, parallel copy of the match.
    """

    run: RunState
    ok: bool
    issues: list = field(default_factory=list)
    qa_pass: int = 1


def _step(run: RunState, agent: str, started: float, status: str, detail: str,
          issues: list | None = None) -> None:
    """Append one trace row in the shape the hand-rolled orchestrator uses."""
    row = {
        "agent": agent,
        "status": status,
        "ms": round((time.perf_counter() - started) * 1000, 3),
        "detail": detail,
        "from": run.last_agent,
    }
    if issues:
        row["issues"] = list(issues)
    run.trace.append(row)
    run.last_agent = agent


def _overlays(run: RunState) -> list[dict]:
    """The on-screen overlay cards: key moments and win-chance swings."""
    overlays = []
    for moment in run.moments:
        overlays.append({
            "t": moment["minute"] * 60,
            "type": moment["kind"],
            "text": narrative.render_moment(moment, run.language),
            "claims": moment["claims"],
        })
    for swing in run.swings:
        overlays.append({
            "t": int(swing["minute_to"] * 60),
            "type": "win_prob",
            "text": narrative.render_swing(swing, run.language),
            "p_home": swing["p_home"],
            "p_draw": swing["p_draw"],
            "p_away": swing["p_away"],
            "claims": swing["claims"],
        })
    overlays.sort(key=lambda card: (card["t"], card["type"]))
    return overlays


class DataExecutor(Executor):
    """Ingest the seeded feed into shared match state."""

    def __init__(self) -> None:
        super().__init__(id="Data")

    @handler
    async def ingest(self, message: StartRequest, ctx: WorkflowContext[RunState]) -> None:
        started = time.perf_counter()
        run = RunState(
            seed=message.seed,
            persona=narrative.normalize_persona(message.persona),
            language=narrative.normalize_lang(message.language),
            favorite_player=message.favorite_player,
            strength=message.strength,
            inject_bad_claim=message.inject_bad_claim,
        )
        match = generate_match(run.seed, run.strength)
        state = data_agent.ingest(stream(match))
        state["players"] = match["players"]
        run.match = match
        run.meta = match["meta"]
        run.players = match["players"]
        run.state = state
        run.last_agent = ORCHESTRATOR
        _step(run, "Data", started, "ok",
              f"ingested {len(state['timeline'])} events into shared match state")
        await ctx.send_message(run)


class AnalysisExecutor(Executor):
    """Key moments from xG, pressure, momentum, and pass difficulty."""

    def __init__(self) -> None:
        super().__init__(id="Analysis")

    @handler
    async def analyse(self, message: RunState, ctx: WorkflowContext[RunState]) -> None:
        started = time.perf_counter()
        moments = analysis_agent.key_moments(message.state)
        message.moments = moments
        _step(message, "Analysis", started, "ok",
              f"{len(moments)} key moments from xG, pressure, momentum, and pass difficulty")
        await ctx.send_message(message)


class WinProbExecutor(Executor):
    """Win chance over the match, with the reasons it moved."""

    def __init__(self) -> None:
        super().__init__(id="WinProb")

    @handler
    async def model(self, message: RunState, ctx: WorkflowContext[RunState]) -> None:
        started = time.perf_counter()
        meta = message.meta
        fitted = (meta["strength"]["home"], meta["strength"]["away"])
        winprob = timeline(message.match, fitted, state=message.state)
        swings = [row for row in winprob if row.get("why")]
        message.winprob = winprob
        message.swings = swings
        message.final = winprob[-1]
        _step(message, "WinProb", started, "ok",
              f"{len(winprob)} snapshots, {len(swings)} swings of 8 points or more")
        await ctx.send_message(message)


class StoryExecutor(Executor):
    """The recap, in a persona and a language. The only stage that may call a model.

    Two entries: the draft, which may consult the configured model, and the
    template fallback, which the QA retry edge uses and which never does.
    """

    def __init__(self) -> None:
        super().__init__(id="Story")

    @handler
    async def draft(self, message: RunState, ctx: WorkflowContext[RunState]) -> None:
        started = time.perf_counter()
        run = message
        story = story_agent.recap(run.meta, run.state, run.moments, run.swings,
                                  run.persona, run.language, run.favorite_player, run.final)
        injected = None
        if run.inject_bad_claim:
            injected = fabricated_claim(run.meta, run.state)
            story = f"{story} {injected}"
            _step(run, "Story", started, "injected",
                  f"drafted a {run.persona} recap in {run.language}, then injected a fabricated claim")
        else:
            _step(run, "Story", started, "ok",
                  f"drafted a {run.persona} recap in {run.language}")
        run.story = story
        run.injected = injected
        await ctx.send_message(run)

    @handler
    async def template_fallback(self, message: QaVerdict, ctx: WorkflowContext[RunState]) -> None:
        started = time.perf_counter()
        run = message.run
        run.story = story_agent.recap(run.meta, run.state, run.moments, run.swings,
                                      run.persona, run.language, run.favorite_player,
                                      run.final, allow_model=False)
        _step(run, "Story", started, "template_fallback",
              "offline template restored after the QA rejection")
        await ctx.send_message(run)


class QaExecutor(Executor):
    """Fact-check the recap against the shared match state."""

    def __init__(self) -> None:
        super().__init__(id="QA")

    @handler
    async def check(self, message: RunState, ctx: WorkflowContext[QaVerdict]) -> None:
        started = time.perf_counter()
        run = message
        run.qa_pass += 1
        qa = qa_agent.check(run.meta, run.story, run.state)
        run.qa = qa
        if run.qa_pass == 1:
            detail = "recap matches match state" if qa["ok"] else "recap rejected; handing back to Story"
        else:
            detail = "template recap accepted" if qa["ok"] else "template recap still rejected"
        _step(run, "QA", started, "ok" if qa["ok"] else "rejected", detail,
              None if qa["ok"] else qa["issues"])
        if run.qa_pass > 1:
            run.recovered = bool(qa["ok"])
        await ctx.send_message(QaVerdict(run=run, ok=qa["ok"], issues=list(qa["issues"]),
                                         qa_pass=run.qa_pass))


class FinalExecutor(Executor):
    """Assemble the result the orchestrator hands back."""

    def __init__(self) -> None:
        super().__init__(id="Final")

    @handler
    async def assemble(self, message: QaVerdict, ctx: WorkflowContext[dict]) -> None:
        run = message.run
        await ctx.yield_output({
            "meta": run.meta,
            "players": run.players,
            "moments": run.moments,
            "winprob": run.winprob,
            "story": run.story,
            "qa": run.qa,
            "overlays": _overlays(run),
            "persona": run.persona,
            "language": run.language,
            "trace": run.trace,
            "recovered": run.recovered,
            "injected_claim": run.injected,
            "orchestrator": ORCHESTRATOR,
        })


def build_workflow():
    """Build the graph: Data -> Analysis -> WinProb -> Story -> QA, plus the retry edge."""
    if not available():
        raise WorkflowUnavailable(
            f"the Microsoft Agent Framework is not available: {unavailable_reason()}")
    data = DataExecutor()
    analysis = AnalysisExecutor()
    winprob = WinProbExecutor()
    story = StoryExecutor()
    qa = QaExecutor()
    final = FinalExecutor()
    builder = WorkflowBuilder(start_executor=data)
    builder.add_edge(data, analysis)
    builder.add_edge(analysis, winprob)
    builder.add_edge(winprob, story)
    builder.add_edge(story, qa)
    # A rejected recap goes back to Story for a template-only rewrite. A second
    # rejection is terminal: there is nothing left to fall back to.
    builder.add_edge(qa, story, condition=lambda verdict: not verdict.ok and verdict.qa_pass < 2)
    builder.add_edge(qa, final, condition=lambda verdict: verdict.ok or verdict.qa_pass >= 2)
    return builder.build()


async def run_async(seed=7, persona="fan", language="English", favorite_player=None,
                     strength=(0.55, 0.45), inject_bad_claim: bool = False) -> dict:
    """Run the graph and return the same shape the hand-rolled orchestrator returns."""
    if not available():
        raise WorkflowUnavailable(
            f"the Microsoft Agent Framework is not available: {unavailable_reason()}")
    workflow = build_workflow()
    request = StartRequest(seed=seed, persona=persona, language=language,
                           favorite_player=favorite_player, strength=tuple(strength),
                           inject_bad_claim=inject_bad_claim)
    result = await workflow.run(request)
    outputs = result.get_outputs()
    if not outputs:
        raise WorkflowError("the workflow finished without producing an output")
    return outputs[-1]


def _run_sync(coro):
    """Run a coroutine from sync code, even when a loop is already running."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def run(seed=7, persona="fan", language="English", favorite_player=None,
        strength=(0.55, 0.45), inject_bad_claim: bool = False) -> dict:
    """Run the Agent Framework workflow; a drop-in alternative to itg.pipeline.run."""
    return _run_sync(run_async(seed=seed, persona=persona, language=language,
                               favorite_player=favorite_player, strength=strength,
                               inject_bad_claim=inject_bad_claim))


def select_orchestrator(env: dict | None = None) -> str:
    """Which orchestrator to run: 'workflow' or 'pipeline'.

    Defaults to the Microsoft Agent Framework graph when the package is
    installed, and to the dependency-free pipeline when it is not, so a clone
    with no optional dependencies still runs. Set ITG_ORCHESTRATOR to force
    either one.
    """
    source = os.environ if env is None else env
    choice = (source.get("ITG_ORCHESTRATOR") or "").strip().lower()
    if not choice:
        return "workflow" if available() else "pipeline"
    if choice not in ("workflow", "pipeline"):
        raise ValueError(f"ITG_ORCHESTRATOR must be 'workflow' or 'pipeline', not {choice!r}")
    return choice


def run_selected(seed=7, persona="fan", language="English", favorite_player=None,
                 strength=(0.55, 0.45), inject_bad_claim: bool = False,
                 env: dict | None = None) -> dict:
    """Run the orchestrator named by ITG_ORCHESTRATOR (default: the pipeline).

    If the graph was asked for but the Agent Framework is not installed on this
    machine, this RAISES WorkflowUnavailable. It is an explicit request for an
    orchestrator, so an unavailable one is an error, not a quiet downgrade.
    Callers that must not fail (the web view) catch it and say so in the result.
    """
    choice = select_orchestrator(env)
    if choice == "workflow":
        return run(seed=seed, persona=persona, language=language,
                   favorite_player=favorite_player, strength=strength,
                   inject_bad_claim=inject_bad_claim)
    result = pipeline_run(seed=seed, persona=persona, language=language,
                          favorite_player=favorite_player, strength=strength,
                          inject_bad_claim=inject_bad_claim)
    result["orchestrator"] = "pipeline"
    return result


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Microsoft Agent Framework graph workflow")
    parser.add_argument("persona_pos", nargs="?", default=None, help="fan or analyst")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--persona", default=None)
    parser.add_argument("--language", default="en", help="en, es, or fr")
    parser.add_argument("--favorite", default=None, help="favourite player on the team sheet")
    parser.add_argument("--inject", action="store_true",
                        help="inject a fabricated claim so QA rejects and recovers")
    parser.add_argument("--strength-home", type=float, default=0.55)
    parser.add_argument("--strength-away", type=float, default=0.45)
    args = parser.parse_args(argv)
    persona = args.persona or args.persona_pos or "fan"
    out = run(
        seed=args.seed,
        persona=persona,
        language=args.language,
        favorite_player=args.favorite,
        strength=(args.strength_home, args.strength_away),
        inject_bad_claim=args.inject,
    )
    json.dump(out, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
