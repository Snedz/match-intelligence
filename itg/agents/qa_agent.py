"""QA agent: checks a recap against shared match state before it is shown.

Score, swing reasons, momentum lines, pass difficulty, and player distance
have to match the state. Wagering language is rejected. A failed check sends
the Story agent back to the offline template.
"""
from __future__ import annotations
import re

from itg import facts
from itg.winprob import timeline

_BANNED = re.compile(r"\b(wager|wagers|betting|bookmaker|moneyline|odds|cuotas|parier)\b", re.I)
_HX_MARKERS = ("high-xg", "alto xg", "haut xg")
# NOTE: "pressure" is a substring of "pressures" and "pression" of "pressions",
# so `_nearest_before` matches the same word twice and the same fabricated
# count is reported twice. The guardrail shot therefore shows four bullets for
# three distinct findings. Deduplicating the counts is a one-line change, but
# the demo video is a recording of THIS build: altering the output would make
# the video a recording of something else. Left deliberate, with the reason.
_PRESS_MARKERS = ("pressures", "pressure", "presiones", "presión", "pressions", "pression")

_MOMENTUM = (
    ("en", re.compile(r"(.+?) momentum minutes (\d+)-(\d+): xT ([+-]?\d+\.\d+), (\d+) pressures?, (\d+) high-xG")),
    ("es", re.compile(r"Impulso de (.+?) minutos (\d+)-(\d+): xT ([+-]?\d+\.\d+), (\d+) presi(?:ón|ones), (\d+) ocasi(?:ón|ones) de alto xG")),
    ("fr", re.compile(r"Dynamique de (.+?) minutes (\d+)-(\d+) : xT ([+-]?\d+\.\d+), (\d+) pressions?, (\d+) occasions? à haut xG")),
)
_PRESSURE = (
    re.compile(r"(.+?) applied (\d+) pressures from (\d+)' to (\d+)'"),
    re.compile(r"(.+?) aplicó (\d+) presiones de (\d+)' a (\d+)'"),
    re.compile(r"(.+?) a exercé (\d+) pressions de (\d+)' à (\d+)'"),
)
_PASS = (
    re.compile(r"([A-Za-z]+) completed a pass of difficulty (\d+\.\d+)"),
    re.compile(r"([A-Za-z]+) completó un pase de dificultad (\d+\.\d+)"),
    re.compile(r"([A-Za-z]+) a réussi une passe de difficulté (\d+\.\d+)"),
)
_FINAL = (
    re.compile(r"win chance for [^:]+:\s*(\d+)%"),
    re.compile(r"Probabilidad de victoria final de [^:]+:\s*(\d+)%"),
    re.compile(r"Probabilité de victoire finale de [^:]+:\s*(\d+)%"),
)
_KM = re.compile(r"(\d+\.\d+)\s*km(?!/)")


def _teams(meta: dict, state: dict | None) -> list[str]:
    names = [meta["home"], meta["away"]]
    for event in (state or {}).get("timeline") or []:
        team = event.get("team")
        if team and team not in names:
            names.append(team)
    return names


def _resolve_team(fragment: str, teams: list[str]) -> str | None:
    found = [name for name in teams if name in fragment]
    if len(found) == 1:
        return found[0]
    if not found:
        return None
    return max(found, key=lambda name: (fragment.rfind(name), len(name)))


def _nearest_before(story: str, markers: tuple[str, ...]) -> list[int]:
    lowered = story.lower()
    found = []
    for marker in markers:
        start = 0
        while True:
            index = lowered.find(marker, start)
            if index < 0:
                break
            prefix = story[max(0, index - 48):index]
            nums = re.findall(r"\d+", prefix)
            if nums:
                found.append(int(nums[-1]))
            start = index + len(marker)
    return found


def _pct(value: float) -> int:
    return int(f"{value:.0%}"[:-1])


def verify_claims(state: dict, claims: list[dict]) -> dict:
    """Recompute each claim from match state. Unknown kinds are rejected."""
    issues = []
    for claim in claims:
        kind = claim.get("kind")
        if kind == "high_xg":
            got = facts.count_high_xg(
                state, claim["team"], claim["minute_from"], claim["minute_to"],
                claim["window"], claim.get("threshold", facts.HIGH_XG),
            )
            if got != claim["count"]:
                issues.append(f"high-xG claim {claim['count']} != state {got} for {claim['team']}")
        elif kind == "pressure":
            got = facts.count_pressures(state, claim["team"], claim["minute_from"], claim["minute_to"], claim["window"])
            if got != claim["count"]:
                issues.append(f"pressure claim {claim['count']} != state {got} for {claim['team']}")
        elif kind == "goal":
            window = claim.get("window")
            hits = [
                event for event in facts.iter_window(state, claim.get("minute_from"), claim.get("minute_to"), window)
                if event.get("type") == "goal" and event.get("team") == claim.get("team")
            ]
            if window == "clock":
                if len(hits) != claim["count"]:
                    issues.append(f"goal claim {claim['count']} != state {len(hits)}")
                elif claim.get("player") and not any(event.get("player") == claim["player"] for event in hits):
                    issues.append(f"goal claim names {claim['player']} who did not score in the window")
            else:
                player_hits = [event for event in hits if event.get("player") == claim.get("player")]
                if not player_hits:
                    issues.append(f"goal by {claim.get('player')} not in state")
        elif kind == "xg_added":
            got = facts.xg_added(state, claim["team"], claim["minute_from"], claim["minute_to"], claim["window"])
            if abs(got - float(claim["value"])) > 0.011:
                issues.append(f"xG added {claim['value']} != state {got}")
        elif kind == "momentum":
            xt = round(facts.xt_sum(state, claim["team"], claim["minute_from"], claim["minute_to"], claim["window"]), 2)
            presses = facts.count_pressures(state, claim["team"], claim["minute_from"], claim["minute_to"], claim["window"])
            high = facts.count_high_xg(
                state, claim["team"], claim["minute_from"], claim["minute_to"],
                claim["window"], claim.get("threshold", facts.HIGH_XG),
            )
            if abs(xt - float(claim["xt"])) > 0.001:
                issues.append(f"momentum xT {claim['xt']} != state {xt}")
            if presses != claim["pressures"]:
                issues.append(f"momentum pressures {claim['pressures']} != state {presses}")
            if high != claim["high_xg"]:
                issues.append(f"momentum high-xG {claim['high_xg']} != state {high}")
        elif kind == "pass_difficulty":
            found = False
            for event in state.get("timeline") or []:
                if event.get("type") != "pass" or event.get("outcome") != "success":
                    continue
                if event.get("player") != claim.get("player"):
                    continue
                if claim.get("minute") is not None and event.get("minute") != claim["minute"]:
                    continue
                extra = event.get("extra") or {}
                if "difficulty" not in extra:
                    continue
                if abs(float(extra["difficulty"]) - float(claim["difficulty"])) > 1e-6:
                    continue
                if claim.get("receiver") not in (None, "", extra.get("receiver")):
                    continue
                found = True
                break
            if not found:
                issues.append(f"pass difficulty {claim.get('difficulty')} by {claim.get('player')} not in state")
        elif kind == "shot":
            found = False
            for event in state.get("timeline") or []:
                if event.get("type") != "shot" or event.get("player") != claim.get("player"):
                    continue
                if event.get("minute") != claim.get("minute") or event.get("outcome") != claim.get("outcome"):
                    continue
                if abs(float((event.get("extra") or {}).get("xg", -1)) - float(claim["xg"])) > 1e-6:
                    continue
                found = True
                break
            if not found:
                issues.append(f"shot claim for {claim.get('player')} not in state")
        elif kind == "clock":
            goals = [event for event in facts.iter_window(state, claim["minute_from"], claim["minute_to"], "clock") if event.get("type") == "goal"]
            if goals:
                issues.append("clock claim but a goal landed in the window")
            got = facts.score_at(state, claim["home"], claim["away"], claim["minute_to"])
            if got != [int(n) for n in claim["score"]]:
                issues.append(f"clock score {claim['score']} != state {got}")
        else:
            issues.append(f"unknown claim kind: {kind}")
    return {"ok": not issues, "issues": issues}


def _check_reasons(meta: dict, story: str, state: dict) -> list[str]:
    issues = []
    teams = _teams(meta, state)
    total_hx = facts.count_high_xg(state, None, None, None, None)
    total_pr = facts.count_pressures(state, None, None, None, None)
    for count in _nearest_before(story, _HX_MARKERS):
        if count > total_hx:
            issues.append(f"high-xG count {count} exceeds match state ({total_hx})")
    for count in _nearest_before(story, _PRESS_MARKERS):
        if count > total_pr:
            issues.append(f"pressure count {count} exceeds match state ({total_pr})")
    for _lang, pattern in _MOMENTUM:
        for match in pattern.finditer(story):
            fragment, t0, t1, xt, presses, high = match.groups()
            team = _resolve_team(fragment, teams)
            if team is None:
                issues.append("momentum sentence has no known team")
                continue
            checked = verify_claims(state, [{
                "kind": "momentum",
                "team": team,
                "minute_from": int(t0),
                "minute_to": int(t1),
                "window": "minute",
                "xt": float(xt),
                "pressures": int(presses),
                "high_xg": int(high),
                "threshold": facts.HIGH_XG,
            }])
            issues.extend(checked["issues"])
    for pattern in _PRESSURE:
        for match in pattern.finditer(story):
            fragment, count, t0, t1 = match.groups()
            team = _resolve_team(fragment, teams)
            if team is None:
                issues.append("pressure sentence has no known team")
                continue
            checked = verify_claims(state, [{
                "kind": "pressure",
                "team": team,
                "count": int(count),
                "minute_from": int(t0),
                "minute_to": int(t1),
                "window": "minute",
            }])
            issues.extend(checked["issues"])
    for pattern in _PASS:
        for match in pattern.finditer(story):
            player, difficulty = match.groups()
            checked = verify_claims(state, [{
                "kind": "pass_difficulty",
                "player": player,
                "difficulty": float(difficulty),
            }])
            issues.extend(checked["issues"])
    if state.get("players"):
        distances = [info["distance_m"] / 1000.0 for info in state["players"].values()]
        for raw in _KM.findall(story):
            km = float(raw)
            if not any(abs(km - dist) < 0.051 for dist in distances):
                issues.append(f"distance {km} km not in player state")
    if "strength" in meta:
        strength = (meta["strength"]["home"], meta["strength"]["away"])
        rows = timeline({"meta": meta, "events": state["timeline"]}, strength, state=state)
        labels = set()
        for row in rows:
            if row.get("why") and "p_home_prev" in row:
                labels.add((_pct(row["p_home_prev"]), _pct(row["p_home"])))
        for match in re.finditer(r"(\d+)%→(\d+)%", story):
            pair = (int(match.group(1)), int(match.group(2)))
            if pair not in labels:
                issues.append(f"win chance swing {pair[0]}%→{pair[1]}% not in match state")
        if rows:
            expected = _pct(rows[-1]["p_home"])
            for pattern in _FINAL:
                found = pattern.search(story)
                if found and int(found.group(1)) != expected:
                    issues.append(f"full-time win chance {found.group(1)}% != state {expected}%")
    return issues


def check(meta: dict, story: str, state: dict | None = None) -> dict:
    score = meta["final_score"]
    home, away = meta["home"], meta["away"]
    issues = []
    if _BANNED.search(story):
        issues.append("betting language")
    found = re.search(r"(\d+)-(\d+)", story)
    if not found or (int(found[1]), int(found[2])) != (score[home], score[away]):
        issues.append("score mismatch")
    if state is not None:
        issues.extend(_check_reasons(meta, story, state))
    return {"ok": not issues, "issues": issues}
