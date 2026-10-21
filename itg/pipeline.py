"""Orchestrator: ingest -> interpret -> explain -> render -> personalize, with a QA retry loop.
Later this becomes a Microsoft Agent Framework graph workflow (see PLAN.md)."""
import json, sys
from itg.generator import generate_match, stream
from itg.agents import data_agent, analysis_agent, story_agent, qa_agent

def run(seed=7, persona="fan", language="English", favorite_player=None) -> dict:
    match = generate_match(seed)
    state = data_agent.ingest(stream(match))
    moments = analysis_agent.key_moments(state)
    story = story_agent.recap(match["meta"], state, moments, persona, language, favorite_player)
    qa = qa_agent.check(match["meta"], story)
    if not qa["ok"]:  # handoff back: regenerate with the safe template
        meta = match["meta"]
        story = f"{meta['home']} {meta['final_score'][meta['home']]}-{meta['final_score'][meta['away']]} {meta['away']}. " + " ".join(m["why"] for m in moments[:3])
        qa = qa_agent.check(match["meta"], story)
    overlays = [{"t": m["minute"] * 60, "type": m["kind"], "text": m["why"]} for m in moments]
    return {"meta": match["meta"], "moments": moments, "story": story, "qa": qa, "overlays": overlays}

if __name__ == "__main__":
    persona = sys.argv[1] if len(sys.argv) > 1 else "fan"
    print(json.dumps(run(persona=persona), indent=2, default=str))
