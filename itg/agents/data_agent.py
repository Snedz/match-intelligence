"""Data agent: ingests the live feed and maintains shared match state."""
from __future__ import annotations
from collections import defaultdict


def ingest(events) -> dict:
    passes = defaultdict(lambda: [0, 0])
    shots = defaultdict(int)
    xg = defaultdict(float)
    pressures = defaultdict(int)
    tackles = defaultdict(int)
    carries = defaultdict(int)
    xt = defaultdict(float)
    pass_diff = defaultdict(list)
    player_touches = defaultdict(int)
    goals = []
    timeline = []
    for event in events:
        team = event["team"]
        extra = event.get("extra") or {}
        if event["type"] == "pass":
            passes[team][1] += 1
            passes[team][0] += event["outcome"] == "success"
            if event.get("player"):
                player_touches[event["player"]] += 1
            if "difficulty" in extra:
                pass_diff[team].append(extra["difficulty"])
            if event["outcome"] == "success":
                xt[team] += float(extra.get("xt_delta") or 0)
        elif event["type"] == "carry":
            carries[team] += 1
            if event.get("player"):
                player_touches[event["player"]] += 1
            if event["outcome"] == "success":
                xt[team] += float(extra.get("xt_delta") or 0)
        elif event["type"] == "shot":
            shots[team] += 1
            xg[team] = round(xg[team] + extra["xg"], 3)
        elif event["type"] == "pressure":
            pressures[team] += 1
        elif event["type"] == "tackle":
            tackles[team] += 1
        elif event["type"] == "goal":
            goals.append(event)
        timeline.append(event)
    return {
        "passes": passes,
        "shots": shots,
        "xg": xg,
        "pressures": pressures,
        "tackles": tackles,
        "carries": dict(carries),
        "xt": {team: round(value, 3) for team, value in xt.items()},
        "pass_difficulty": {
            team: round(sum(values) / len(values), 3) if values else 0.0
            for team, values in pass_diff.items()
        },
        "goals": goals,
        "player_touches": player_touches,
        "pass_accuracy": {team: round(ok / n, 3) if n else 0 for team, (ok, n) in passes.items()},
        "timeline": timeline,
    }
