"""Analysis agent: key moments plus momentum and pass-difficulty explainers.

Every moment carries numeric claims the QA agent can recompute from match state.
"""
from __future__ import annotations

from itg import facts, narrative


def _select(moments: list[dict], top: int) -> list[dict]:
    ranked = sorted(moments, key=lambda m: (-m["weight"], m["minute"], m["kind"]))
    pinned = []
    for kind in ("momentum", "pass_difficulty"):
        for moment in ranked:
            if moment["kind"] == kind:
                pinned.append(moment)
                break
    out = []
    for moment in pinned + ranked:
        if any(moment is other for other in out):
            continue
        out.append(moment)
        if len(out) >= max(top, len(pinned)):
            break
    return out


def _momentum(state: dict) -> dict | None:
    teams: list[str] = []
    for event in state["timeline"]:
        if event.get("team") and event["team"] not in teams:
            teams.append(event["team"])
    best = None
    for start in range(0, 90, 10):
        end = start + 9
        for team in teams:
            xt = round(facts.xt_sum(state, team, start, end, "minute"), 2)
            presses = facts.count_pressures(state, team, start, end, "minute")
            high = facts.count_high_xg(state, team, start, end, "minute")
            index = xt + 0.02 * presses + 0.05 * high
            if best is None or index > best[0]:
                best = (index, team, start, end, xt, presses, high)
    if best is None:
        return None
    index, team, start, end, xt, presses, high = best
    moment = {
        "minute": start,
        "team": team,
        "player": "",
        "kind": "momentum",
        "weight": min(0.88, 0.35 + max(0.0, index)),
        "facts": {
            "team": team,
            "minute_from": start,
            "minute_to": end,
            "xt": xt,
            "pressures": presses,
            "high_xg": high,
            "index": round(index, 3),
        },
        "claims": [{
            "kind": "momentum",
            "team": team,
            "minute_from": start,
            "minute_to": end,
            "window": "minute",
            "xt": xt,
            "pressures": presses,
            "high_xg": high,
            "threshold": facts.HIGH_XG,
        }],
    }
    moment["why"] = narrative.render_moment(moment, "en")
    return moment


def _hard_pass(state: dict) -> dict | None:
    passes = [
        event for event in state["timeline"]
        if event["type"] == "pass" and event["outcome"] == "success" and "difficulty" in (event.get("extra") or {})
    ]
    if not passes:
        return None
    event = max(passes, key=lambda item: (item["extra"]["difficulty"], -item["minute"], -item["id"]))
    extra = event["extra"]
    receiver = extra.get("receiver") or ""
    moment = {
        "minute": event["minute"],
        "team": event["team"],
        "player": event["player"],
        "kind": "pass_difficulty",
        "weight": float(extra["difficulty"]) * 0.85,
        "facts": {
            "player": event["player"],
            "team": event["team"],
            "minute": event["minute"],
            "difficulty": extra["difficulty"],
            "distance_m": extra.get("distance_m", 0),
            "receiver": receiver,
        },
        "claims": [{
            "kind": "pass_difficulty",
            "team": event["team"],
            "player": event["player"],
            "minute": event["minute"],
            "difficulty": extra["difficulty"],
            "receiver": receiver,
            "distance_m": extra.get("distance_m", 0),
        }],
    }
    moment["why"] = narrative.render_moment(moment, "en")
    return moment


def key_moments(state: dict, top: int = 5) -> list[dict]:
    moments = []
    for event in state["timeline"]:
        if event["type"] == "goal":
            scoreline = " / ".join(f"{club} {goals}" for club, goals in event["extra"]["score"].items())
            moment = {
                "minute": event["minute"],
                "team": event["team"],
                "player": event["player"],
                "kind": "goal",
                "weight": 1.0,
                "facts": {"player": event["player"], "scoreline": scoreline, "team": event["team"], "minute": event["minute"]},
                "claims": [{
                    "kind": "goal",
                    "team": event["team"],
                    "player": event["player"],
                    "minute": event["minute"],
                    "count": 1,
                    "window": "minute",
                    "minute_from": event["minute"],
                    "minute_to": event["minute"],
                }],
            }
            moment["why"] = narrative.render_moment(moment, "en")
            moments.append(moment)
        elif event["type"] == "shot" and event["extra"]["xg"] >= 0.3 and event["outcome"] != "goal":
            moment = {
                "minute": event["minute"],
                "team": event["team"],
                "player": event["player"],
                "kind": "big_chance",
                "weight": event["extra"]["xg"],
                "facts": {
                    "player": event["player"],
                    "team": event["team"],
                    "minute": event["minute"],
                    "xg": event["extra"]["xg"],
                    "outcome": event["outcome"],
                },
                "claims": [{
                    "kind": "shot",
                    "team": event["team"],
                    "player": event["player"],
                    "minute": event["minute"],
                    "xg": event["extra"]["xg"],
                    "outcome": event["outcome"],
                }],
            }
            moment["why"] = narrative.render_moment(moment, "en")
            moments.append(moment)
    windows: dict[tuple[str, int], int] = {}
    for event in state["timeline"]:
        if event["type"] == "pressure":
            key = (event["team"], event["minute"] // 5)
            windows[key] = windows.get(key, 0) + 1
    for (team, bucket), count in windows.items():
        if count < 6:
            continue
        start, end = bucket * 5, bucket * 5 + 4
        moment = {
            "minute": start,
            "team": team,
            "player": "",
            "kind": "pressure_surge",
            "weight": min(0.9, count / 10),
            "facts": {"team": team, "count": count, "minute_from": start, "minute_to": end},
            "claims": [{
                "kind": "pressure",
                "team": team,
                "count": count,
                "minute_from": start,
                "minute_to": end,
                "window": "minute",
            }],
        }
        moment["why"] = narrative.render_moment(moment, "en")
        moments.append(moment)
    momentum = _momentum(state)
    if momentum:
        moments.append(momentum)
    hard = _hard_pass(state)
    if hard:
        moments.append(hard)
    return _select(moments, top)
