"""Orchestrator: ingest -> interpret -> explain -> render -> personalize, with a QA retry loop.

Later this becomes a Microsoft Agent Framework graph workflow (see PLAN.md).
Offline templates always run with no keys. Win-chance lines are match intelligence.
"""
from __future__ import annotations
import argparse
import json
import sys

from itg import narrative
from itg.agents import analysis_agent, data_agent, qa_agent, story_agent
from itg.generator import generate_match, stream
from itg.winprob import timeline


def run(seed=7, persona="fan", language="English", favorite_player=None, strength=(0.55, 0.45)) -> dict:
    match = generate_match(seed, strength)
    state = data_agent.ingest(stream(match))
    state["players"] = match["players"]
    moments = analysis_agent.key_moments(state)
    meta = match["meta"]
    fitted = (meta["strength"]["home"], meta["strength"]["away"])
    winprob = timeline(match, fitted, state=state)
    swings = [row for row in winprob if row.get("why")]
    final = winprob[-1]
    lang = narrative.normalize_lang(language)
    who = narrative.normalize_persona(persona)
    story = story_agent.recap(meta, state, moments, swings, who, lang, favorite_player, final)
    qa = qa_agent.check(meta, story, state)
    if not qa["ok"]:
        story = story_agent.recap(meta, state, moments, swings, who, lang, favorite_player, final, allow_model=False)
        qa = qa_agent.check(meta, story, state)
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
    }


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Synthetic match intelligence pipeline")
    parser.add_argument("persona_pos", nargs="?", default=None, help="fan or analyst")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--persona", default=None)
    parser.add_argument("--language", default="en", help="en, es, or fr")
    parser.add_argument("--favorite", default=None, help="favourite player on the team sheet")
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
    )
    json.dump(out, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
