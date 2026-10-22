"""HTTP view of one seeded synthetic match.

The pitch, overlay cards, and win-chance ribbon all come from the pipeline.
Persona, language, and favourite player are rendered with the offline templates.
"""
from __future__ import annotations

from itg.generator import generate_match
from itg.pipeline import run

DURATION_S = 90 * 60
SPEED = 30


def _favorite(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip()
    return text or None


def _event(event: dict) -> dict:
    extra = event.get("extra") or {}
    slim = {
        "id": event["id"],
        "t": event["minute"] * 60 + int(event.get("second") or 0),
        "minute": event["minute"],
        "second": int(event.get("second") or 0),
        "team": event["team"],
        "player": event["player"],
        "type": event["type"],
        "x": event["x"],
        "y": event["y"],
        "end_x": event.get("end_x"),
        "end_y": event.get("end_y"),
        "outcome": event.get("outcome") or "",
    }
    if "xg" in extra:
        slim["xg"] = extra["xg"]
    return slim


def _roster(meta: dict, players: dict) -> list[dict]:
    order = {meta["home"]: 0, meta["away"]: 1}
    rows = [
        {
            "name": name,
            "team": info["team"],
            "position": info["position"],
            "shirt": info["shirt"],
        }
        for name, info in players.items()
    ]
    rows.sort(key=lambda row: (order.get(row["team"], 9), row["shirt"], row["name"]))
    return rows


def view(seed: int = 7, persona: str = "fan", language: str = "en",
         favorite: str | None = None, inject: bool = False) -> dict:
    chosen = _favorite(favorite)
    result = run(
        seed=seed,
        persona=persona,
        language=language,
        favorite_player=chosen,
        inject_bad_claim=inject,
    )
    events = [_event(event) for event in generate_match(seed)["events"]]
    win_prob = [card for card in result["overlays"] if card["type"] == "win_prob"]
    return {
        "meta": result["meta"],
        "roster": _roster(result["meta"], result["players"]),
        "events": events,
        "overlays": result["overlays"],
        "winprob": result["winprob"],
        "win_prob": win_prob,
        "story": result["story"],
        "qa": result["qa"],
        "persona": result["persona"],
        "language": result["language"],
        "favorite": chosen,
        "trace": result["trace"],
        "recovered": result["recovered"],
        "injected_claim": result["injected_claim"],
        "duration_s": DURATION_S,
        "speed": SPEED,
    }
