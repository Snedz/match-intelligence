"""Analysis agent: finds key moments and explains WHY they matter (explainability)."""

def key_moments(state: dict, top: int = 5) -> list[dict]:
    moments = []
    tl = state["timeline"]
    for i, e in enumerate(tl):
        if e["type"] == "goal":
            moments.append({"minute": e["minute"], "team": e["team"], "player": e["player"], "kind": "goal",
                            "weight": 1.0, "why": "Goal by " + e["player"] + ", making it " + " / ".join(f"{k} {v}" for k, v in e["extra"]["score"].items()) + "."})
        elif e["type"] == "shot" and e["extra"]["xg"] >= 0.3 and e["outcome"] != "goal":
            moments.append({"minute": e["minute"], "team": e["team"], "player": e["player"], "kind": "big_chance",
                            "weight": e["extra"]["xg"],
                            "why": f"A {int(e['extra']['xg']*100)}% chance (xG {e['extra']['xg']}) was {e['outcome']}."})
    # pressure surge: 5-minute windows with many pressures => "chaos" vs "control"
    windows = {}
    for e in tl:
        if e["type"] == "pressure":
            windows.setdefault((e["team"], e["minute"] // 5), 0)
            windows[(e["team"], e["minute"] // 5)] += 1
    for (team, w), n in windows.items():
        if n >= 6:
            moments.append({"minute": w * 5, "team": team, "player": "", "kind": "pressure_surge", "weight": min(0.9, n / 10),
                            "why": f"{team} pressed {n} times in 5 minutes: the game tilted from control to chaos."})
    return sorted(moments, key=lambda m: -m["weight"])[:top]
