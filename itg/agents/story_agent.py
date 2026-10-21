"""Story agent: turns moments into persona-specific narratives (analyst vs casual fan, any language)."""
from itg.llm import complete

def recap(meta: dict, state: dict, moments: list[dict], persona: str = "fan", language: str = "English",
          favorite_player: str | None = None) -> str:
    score = meta["final_score"]
    h, a = meta["home"], meta["away"]
    lines = [f"{h} {score[h]}-{score[a]} {a}."]
    if persona == "analyst":
        lines.append(f"xG {state['xg'].get(h,0)}-{state['xg'].get(a,0)}; pass accuracy "
                     f"{state['pass_accuracy'].get(h,0):.0%}/{state['pass_accuracy'].get(a,0):.0%}.")
    for m in moments[:3]:
        lines.append(f"{m['minute']}': {m['why']}")
    if favorite_player:
        lines.append(f"{favorite_player}: {state['player_touches'].get(favorite_player, 0)} passes attempted.")
    fallback = " ".join(lines)
    return complete(f"You are a football broadcaster writing for a {persona}. Answer in {language}. Only use given facts.",
                    "Write a short recap from these facts:\n" + fallback, fallback)
