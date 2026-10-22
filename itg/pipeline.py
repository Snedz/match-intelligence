"""Orchestrator: ingest -> interpret -> explain -> render -> personalize, with a QA retry loop.

Later this becomes a Microsoft Agent Framework graph workflow (see PLAN.md).
Offline templates always run with no keys. Win-chance lines are match intelligence.
"""
from __future__ import annotations
import argparse
import json
import sys
import time

from itg import facts, narrative
from itg.agents import analysis_agent, data_agent, qa_agent, story_agent
from itg.generator import generate_match, stream
from itg.winprob import timeline


def fabricated_claim(meta: dict, state: dict) -> str:
    """A deterministic sentence the QA agent must reject.

    The score line is the real one. The swing and the counts are not in
    match state, so the rejection is about the claim itself.
    """
    home, away = meta["home"], meta["away"]
    home_goals = meta["final_score"][home]
    away_goals = meta["final_score"][away]
    high = facts.count_high_xg(state, None, None, None, None) + 5
    presses = facts.count_pressures(state, None, None, None, None) + 5
    return (
        f"{home} {home_goals}-{away_goals} {away}. "
        f"Win chance 99%→1% on {high} high-xG chances under {presses} pressures."
    )


def _step(trace: list, agent: str, started: float, status: str, detail: str, issues: list | None = None) -> None:
    row = {
        "agent": agent,
        "status": status,
        "ms": round((time.perf_counter() - started) * 1000, 3),
        "detail": detail,
        "from": trace[-1]["agent"] if trace else None,
    }
    if issues:
        row["issues"] = list(issues)
    trace.append(row)


def run(seed=7, persona="fan", language="English", favorite_player=None, strength=(0.55, 0.45),
        inject_bad_claim: bool = False) -> dict:
    trace: list[dict] = []
    started = time.perf_counter()
    match = generate_match(seed, strength)
    state = data_agent.ingest(stream(match))
    state["players"] = match["players"]
    _step(trace, "Data", started, "ok", f"ingested {len(state['timeline'])} events into shared match state")

    started = time.perf_counter()
    moments = analysis_agent.key_moments(state)
    _step(trace, "Analysis", started, "ok", f"{len(moments)} key moments from xG, pressure, momentum, and pass difficulty")

    started = time.perf_counter()
    meta = match["meta"]
    fitted = (meta["strength"]["home"], meta["strength"]["away"])
    winprob = timeline(match, fitted, state=state)
    swings = [row for row in winprob if row.get("why")]
    final = winprob[-1]
    _step(trace, "WinProb", started, "ok", f"{len(winprob)} snapshots, {len(swings)} swings of 8 points or more")

    lang = narrative.normalize_lang(language)
    who = narrative.normalize_persona(persona)
    started = time.perf_counter()
    story = story_agent.recap(meta, state, moments, swings, who, lang, favorite_player, final)
    injected = None
    if inject_bad_claim:
        injected = fabricated_claim(meta, state)
        story = f"{story} {injected}"
        _step(trace, "Story", started, "injected", f"drafted a {who} recap in {lang}, then injected a fabricated claim")
    else:
        _step(trace, "Story", started, "ok", f"drafted a {who} recap in {lang}")

    started = time.perf_counter()
    qa = qa_agent.check(meta, story, state)
    _step(
        trace, "QA", started,
        "ok" if qa["ok"] else "rejected",
        "recap matches match state" if qa["ok"] else "recap rejected; handing back to Story",
        None if qa["ok"] else qa["issues"],
    )
    recovered = False
    if not qa["ok"]:
        started = time.perf_counter()
        story = story_agent.recap(meta, state, moments, swings, who, lang, favorite_player, final, allow_model=False)
        _step(trace, "Story", started, "template_fallback", "offline template restored after the QA rejection")
        started = time.perf_counter()
        qa = qa_agent.check(meta, story, state)
        recovered = bool(qa["ok"])
        _step(
            trace, "QA", started,
            "ok" if qa["ok"] else "rejected",
            "template recap accepted" if qa["ok"] else "template recap still rejected",
            None if qa["ok"] else qa["issues"],
        )
    overlays = []
    for moment in moments:
        overlays.append({
            "t": moment["minute"] * 60,
            "type": moment["kind"],
            "text": narrative.render_moment(moment, lang),
            "claims": moment["claims"],
        })
    for swing in swings:
        overlays.append({
            "t": int(swing["minute_to"] * 60),
            "type": "win_prob",
            "text": narrative.render_swing(swing, lang),
            "p_home": swing["p_home"],
            "p_draw": swing["p_draw"],
            "p_away": swing["p_away"],
            "claims": swing["claims"],
        })
    overlays.sort(key=lambda card: (card["t"], card["type"]))
    return {
        "meta": meta,
        "players": match["players"],
        "moments": moments,
        "winprob": winprob,
        "story": story,
        "qa": qa,
        "overlays": overlays,
        "persona": who,
        "language": lang,
        "trace": trace,
        "recovered": recovered,
        "injected_claim": injected,
    }


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Synthetic match intelligence pipeline")
    parser.add_argument("persona_pos", nargs="?", default=None, help="fan or analyst")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--persona", default=None)
    parser.add_argument("--language", default="en", help="en, es, or fr")
    parser.add_argument("--favorite", default=None, help="favourite player on the team sheet")
    parser.add_argument("--inject", action="store_true", help="inject a fabricated claim so QA rejects and recovers")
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
