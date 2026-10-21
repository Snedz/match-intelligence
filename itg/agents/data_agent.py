"""Data agent: ingests the live feed and maintains shared match state (stats)."""
from collections import defaultdict

def ingest(events) -> dict:
    s = {"passes": defaultdict(lambda: [0, 0]), "shots": defaultdict(int), "xg": defaultdict(float),
         "pressures": defaultdict(int), "tackles": defaultdict(int), "goals": [], "player_touches": defaultdict(int),
         "timeline": []}
    for e in events:
        t = e["team"]
        if e["type"] == "pass":
            s["passes"][t][1] += 1
            s["passes"][t][0] += e["outcome"] == "success"
            s["player_touches"][e["player"]] += 1
        elif e["type"] == "shot":
            s["shots"][t] += 1
            s["xg"][t] = round(s["xg"][t] + e["extra"]["xg"], 3)
        elif e["type"] == "pressure":
            s["pressures"][t] += 1
        elif e["type"] == "tackle":
            s["tackles"][t] += 1
        elif e["type"] == "goal":
            s["goals"].append(e)
        s["timeline"].append(e)
    s["pass_accuracy"] = {t: round(a / n, 3) if n else 0 for t, (a, n) in s["passes"].items()}
    return s
