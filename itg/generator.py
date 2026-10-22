"""Synthetic football event generator (fictional clubs and players only).

A possession is a short Markov chain (pass, carry, shot). Action probabilities
depend on team strength and pitch zone, so the totals look football-realistic.
The seed fixes the whole match: events, metadata, and player tracking.

Expected threat is a smooth function of location written for this project.
It is not fit on real matches. See NOTICE before changing it.

On-ball events also carry a SPADL-shaped descriptor (metres, type, result,
body part). That shape is credited in NOTICE; the events themselves are ours.
"""
from __future__ import annotations
import datetime
import json
import math
import random
from dataclasses import asdict, dataclass, field

CLUBS = {
    "Harbor City FC": ["Okafor", "Lindqvist", "Moreau", "Tanaka", "Silva", "Brennan", "Haddad", "Novak", "Reyes", "Adeyemi", "Kowalski"],
    "Northgate United": ["Petrov", "Mensah", "Duarte", "Fischer", "Oyelaran", "Castillo", "Byrne", "Sato", "Nkemelu", "Vidal", "Hartmann"],
}

PITCH_LENGTH_M = 105.0
PITCH_WIDTH_M = 68.0
_ROLES = ["GK", "DEF", "DEF", "DEF", "DEF", "MID", "MID", "MID", "FWD", "FWD", "FWD"]
_CRUISE_KMH = {"GK": 4.1, "DEF": 6.6, "MID": 7.5, "FWD": 6.9}
_REFEREES = ["A. Pell", "M. Corvin", "S. Hale", "J. Okoye", "R. Voss"]
_WEATHER = ["clear", "breeze", "overcast", "light rain"]


@dataclass
class Event:
    id: int
    minute: int
    second: int
    team: str
    player: str
    type: str            # pass | shot | tackle | pressure | possession_change | goal | carry
    x: float             # 0..100, attacking left->right for the team in possession
    y: float             # 0..100
    end_x: float | None = None
    end_y: float | None = None
    outcome: str = "success"
    extra: dict = field(default_factory=dict)


def xt_value(x: float, y: float) -> float:
    """Synthetic expected threat on a 0–100 pitch, attacking left to right.

    Higher toward the opponent goal and in central lanes. This is not a
    published grid and it is not estimated from real match event data.
    """
    dx = (100.0 - x) / 100.0
    dy = (y - 50.0) / 50.0
    central = math.exp(-2.2 * dy * dy)
    progress = math.exp(-2.4 * dx)
    return round(max(0.0, min(0.35, 0.012 + 0.22 * progress * central)), 4)


def _xg(x: float, y: float) -> float:
    """Toy expected-goals: closer and more central = higher."""
    dist = math.hypot(100 - x, 50 - y)
    return round(max(0.02, min(0.75, 0.9 * math.exp(-dist / 12))), 3)


def _meters(x: float, y: float) -> tuple[float, float]:
    return round(x / 100.0 * PITCH_LENGTH_M, 2), round(y / 100.0 * PITCH_WIDTH_M, 2)


def _dist_m(x: float, y: float, nx: float, ny: float) -> float:
    ax, ay = _meters(x, y)
    bx, by = _meters(nx, ny)
    return math.hypot(bx - ax, by - ay)


def _spadl(minute: int, second: int, x, y, end_x, end_y, type_name: str, result_name: str, bodypart: str = "foot") -> dict:
    period = 1 if minute < 45 else 2
    time_seconds = minute * 60 + second if period == 1 else (minute - 45) * 60 + second
    sx, sy = _meters(x, y)
    ex, ey = _meters(x if end_x is None else end_x, y if end_y is None else end_y)
    return {
        "period_id": period,
        "time_seconds": int(time_seconds),
        "start_x": sx,
        "start_y": sy,
        "end_x": ex,
        "end_y": ey,
        "type_name": type_name,
        "result_name": result_name,
        "bodypart_name": bodypart,
    }


def _players(seed: int, events: list[Event], teams: list[str]) -> dict:
    """Per-player distance and speed. Cruise load is synthetic; carries add the ball path."""
    rng = random.Random(seed + 7919)
    players: dict[str, dict] = {}
    for team in teams:
        for index, name in enumerate(CLUBS[team]):
            players[name] = {
                "team": team,
                "position": _ROLES[index],
                "shirt": index + 1,
                "distance_m": 0.0,
                "max_speed_kmh": 0.0,
                "avg_speed_kmh": 0.0,
                "carries": 0,
                "carry_distance_m": 0.0,
                "xt": 0.0,
            }
    cruise = {
        name: _CRUISE_KMH[info["position"]] * (0.94 + 0.12 * rng.random())
        for name, info in players.items()
    }
    extra = {name: 0.0 for name in players}
    max_speed = {
        name: cruise[name] + (2.5 if players[name]["position"] == "GK" else 8.0)
        for name in players
    }
    for event in events:
        name = event.player
        if name not in players:
            continue
        info = event.extra or {}
        if event.type == "carry":
            dist = float(info.get("distance_m") or 0)
            speed = float(info.get("speed_kmh") or 0)
            extra[name] += dist
            players[name]["carries"] += 1
            players[name]["carry_distance_m"] += dist
            max_speed[name] = max(max_speed[name], speed)
            if event.outcome == "success":
                players[name]["xt"] += max(0.0, float(info.get("xt_delta") or 0))
        elif event.type == "pass" and event.outcome == "success":
            players[name]["xt"] += max(0.0, float(info.get("xt_delta") or 0))
            extra[name] += min(8.0, float(info.get("distance_m") or 0) * 0.12)
        elif event.type == "pressure":
            extra[name] += 6.0
            max_speed[name] = max(max_speed[name], 19.0)
        elif event.type == "shot":
            extra[name] += 10.0
            max_speed[name] = max(max_speed[name], 27.0)
        elif event.type == "tackle":
            extra[name] += 5.0
            max_speed[name] = max(max_speed[name], 21.0)
    seconds = 90 * 60
    for name, info in players.items():
        total = cruise[name] / 3.6 * seconds + extra[name]
        info["distance_m"] = round(total, 1)
        info["carry_distance_m"] = round(info["carry_distance_m"], 1)
        info["xt"] = round(info["xt"], 3)
        info["max_speed_kmh"] = round(max_speed[name], 1)
        info["avg_speed_kmh"] = round(total / seconds * 3.6, 2)
    return players


def _clock(event: Event) -> int:
    return event.minute * 60 + event.second


def _decorate(event: Event) -> None:
    """Add synthetic xT and a SPADL-shaped descriptor without touching the match rng."""
    extra = event.extra
    end_x = event.x if event.end_x is None else event.end_x
    end_y = event.y if event.end_y is None else event.end_y
    xt0, xt1 = xt_value(event.x, event.y), xt_value(end_x, end_y)
    if event.type in ("pass", "carry"):
        extra["xt_start"] = xt0
        extra["xt_end"] = xt1
        delta = round(xt1 - xt0, 4)
        if event.outcome != "success":
            delta = round(min(0.0, delta), 4)
        extra["xt_delta"] = delta
    elif event.type == "shot":
        extra["xt_start"] = xt0
    spadl_type = {"pass": "pass", "carry": "dribble", "shot": "shot", "tackle": "tackle"}.get(event.type)
    if spadl_type:
        result = "success" if event.outcome in ("success", "goal", "won") else "fail"
        extra["spadl"] = _spadl(event.minute, event.second, event.x, event.y, event.end_x, event.end_y, spadl_type, result)


def _carry_into(rng: random.Random, event: Event, t_sec: int) -> Event:
    """A successful dribble that arrives at an action we already simulated."""
    end_x, end_y = event.x, event.y
    start_x = min(99, max(1, end_x - rng.uniform(3, 14)))
    start_y = min(99, max(1, end_y + rng.gauss(0, 5)))
    dist_m = _dist_m(start_x, start_y, end_x, end_y)
    speed = round(min(34.0, max(11.0, 14 + dist_m * 0.3 + rng.uniform(-1, 2))), 1)
    minute, second = divmod(t_sec, 60)
    carry = Event(
        0, minute, second, event.team, event.player, "carry",
        round(start_x, 1), round(start_y, 1), round(end_x, 1), round(end_y, 1), "success",
        {"distance_m": round(dist_m, 1), "speed_kmh": speed},
    )
    _decorate(carry)
    return carry


def _with_carries(seed: int, events: list[Event]) -> list[Event]:
    """Insert carries on a separate rng so shots, goals, and xG stay put."""
    rng = random.Random(seed + 424242)
    out: list[Event] = []
    for event in events:
        prev_t = _clock(out[-1]) if out else -10
        cur_t = _clock(event)
        wants = event.type == "shot" or (event.type == "pass" and event.player and rng.random() < 0.45)
        if wants and event.player and cur_t - prev_t >= 2:
            out.append(_carry_into(rng, event, cur_t - 1))
        _decorate(event)
        out.append(event)
    for index, event in enumerate(out, start=1):
        event.id = index
    return out


def generate_match(seed: int = 7, strength: tuple[float, float] = (0.55, 0.45)) -> dict:
    rng = random.Random(seed)
    teams = list(CLUBS)
    events: list[Event] = []
    score = {t: 0 for t in teams}
    t_sec, eid = 0, 0
    possessing = 0
    while t_sec < 90 * 60:
        team = teams[possessing]
        squad = CLUBS[team]
        x, y = rng.uniform(15, 45), rng.uniform(10, 90)
        player = rng.choice(squad)
        for _ in range(rng.randint(1, 12)):
            t_sec += rng.randint(2, 9)
            if x > 78 and rng.random() < 0.35:
                xg = _xg(x, y)
                goal = rng.random() < xg
                speed = round(rng.uniform(55, 120), 1)
                eid += 1
                events.append(Event(
                    eid, t_sec // 60, t_sec % 60, team, player, "shot", round(x, 1), round(y, 1),
                    100.0, 50.0, "goal" if goal else rng.choice(["saved", "off_target", "blocked"]),
                    {"xg": xg, "shot_speed_kmh": speed},
                ))
                if goal:
                    score[team] += 1
                    eid += 1
                    events.append(Event(
                        eid, t_sec // 60, t_sec % 60, team, player, "goal", round(x, 1), round(y, 1),
                        extra={"score": dict(score), "xg": xg},
                    ))
                break
            if rng.random() < 0.25:
                eid += 1
                opp = teams[1 - possessing]
                events.append(Event(
                    eid, t_sec // 60, t_sec % 60, opp, rng.choice(CLUBS[opp]), "pressure",
                    round(100 - x, 1), round(100 - y, 1),
                ))
            nx = min(99, max(1, x + rng.gauss(8, 12)))
            ny = min(99, max(1, y + rng.gauss(0, 18)))
            dist = math.hypot(nx - x, ny - y)
            difficulty = round(min(1.0, dist / 60 + (0.2 if nx > 66 else 0)), 2)
            p_success = strength[possessing] + 0.35 - difficulty * 0.4
            ok = rng.random() < p_success
            receiver = rng.choice([p for p in squad if p != player])
            eid += 1
            events.append(Event(
                eid, t_sec // 60, t_sec % 60, team, player, "pass", round(x, 1), round(y, 1),
                round(nx, 1), round(ny, 1), "success" if ok else "intercepted",
                {"receiver": receiver if ok else None, "distance_m": round(_dist_m(x, y, nx, ny), 1),
                 "difficulty": difficulty, "ball_speed_kmh": round(rng.uniform(25, 85), 1)},
            ))
            if not ok:
                break
            x, y, player = nx, ny, receiver
        else:
            opp = teams[1 - possessing]
            eid += 1
            events.append(Event(
                eid, t_sec // 60, t_sec % 60, opp, rng.choice(CLUBS[opp]), "tackle",
                round(100 - x, 1), round(100 - y, 1), outcome="won",
            ))
        possessing = 1 - possessing
        eid += 1
        events.append(Event(eid, t_sec // 60, t_sec % 60, teams[possessing], "", "possession_change", 50, 50))
    events = _with_carries(seed, events)

    meta_rng = random.Random(seed + 104729)
    kickoff = datetime.datetime(2026, 1, 10, 15, 0, tzinfo=datetime.timezone.utc) + datetime.timedelta(days=int(seed) % 180)
    meta = {
        "seed": seed,
        "match_id": f"SYN{seed:05d}",
        "competition": "Harbor Invitational",
        "season": "2026",
        "date": kickoff.date().isoformat(),
        "kickoff_utc": kickoff.isoformat(),
        "venue": "Synthetic Stadium",
        "city": "Harbor City",
        "referee": _REFEREES[meta_rng.randrange(len(_REFEREES))],
        "attendance": meta_rng.randint(9000, 41000),
        "weather": _WEATHER[meta_rng.randrange(len(_WEATHER))],
        "pitch_m": [PITCH_LENGTH_M, PITCH_WIDTH_M],
        "formation": "4-3-3",
        "periods": [45, 45],
        "home": teams[0],
        "away": teams[1],
        "strength": {"home": strength[0], "away": strength[1]},
        "final_score": score,
        "synthetic": True,
        "schema": "spadl-inspired",
    }
    return {"meta": meta, "players": _players(seed, events, teams), "events": [asdict(e) for e in events]}


def stream(match: dict):
    """Yield events one at a time, like a live feed."""
    yield from match["events"]


if __name__ == "__main__":
    import sys
    print(json.dumps(generate_match(int(sys.argv[1]) if len(sys.argv) > 1 else 7), indent=1))
