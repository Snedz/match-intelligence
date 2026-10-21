"""Synthetic football event generator (100% synthetic: fictional clubs and players).

Concept: a tiny possession-chain simulator. Each possession is a Markov chain of
actions (pass -> pass -> carry -> shot ...). Probabilities depend on team strength
and pitch zone, so stats look football-realistic but no real data is used.
Seeded => reproducible, which makes tests and demos deterministic.
"""
from __future__ import annotations
import json, math, random
from dataclasses import dataclass, asdict, field

CLUBS = {
    "Harbor City FC": ["Okafor", "Lindqvist", "Moreau", "Tanaka", "Silva", "Brennan", "Haddad", "Novak", "Reyes", "Adeyemi", "Kowalski"],
    "Northgate United": ["Petrov", "Mensah", "Duarte", "Fischer", "Oyelaran", "Castillo", "Byrne", "Sato", "Nkemelu", "Vidal", "Hartmann"],
}

@dataclass
class Event:
    id: int
    minute: int
    second: int
    team: str
    player: str
    type: str            # pass | shot | tackle | pressure | possession_change | goal | carry
    x: float             # 0..100, attacking left->right for team in possession
    y: float             # 0..100
    end_x: float | None = None
    end_y: float | None = None
    outcome: str = "success"
    extra: dict = field(default_factory=dict)

def _xg(x: float, y: float) -> float:
    """Toy expected-goals: closer and more central = higher."""
    dist = math.hypot(100 - x, 50 - y)
    return round(max(0.02, min(0.75, 0.9 * math.exp(-dist / 12))), 3)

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
                events.append(Event(eid, t_sec // 60, t_sec % 60, team, player, "shot", round(x, 1), round(y, 1),
                                    outcome="goal" if goal else rng.choice(["saved", "off_target", "blocked"]),
                                    extra={"xg": xg, "shot_speed_kmh": speed}))
                if goal:
                    score[team] += 1
                    eid += 1
                    events.append(Event(eid, t_sec // 60, t_sec % 60, team, player, "goal", round(x, 1), round(y, 1),
                                        extra={"score": dict(score)}))
                break
            # pressure from opponent
            if rng.random() < 0.25:
                eid += 1
                opp = teams[1 - possessing]
                events.append(Event(eid, t_sec // 60, t_sec % 60, opp, rng.choice(CLUBS[opp]), "pressure",
                                    round(100 - x, 1), round(100 - y, 1)))
            nx = min(99, max(1, x + rng.gauss(8, 12)))
            ny = min(99, max(1, y + rng.gauss(0, 18)))
            dist = math.hypot(nx - x, ny - y)
            difficulty = round(min(1.0, dist / 60 + (0.2 if nx > 66 else 0)), 2)
            p_success = strength[possessing] + 0.35 - difficulty * 0.4
            ok = rng.random() < p_success
            receiver = rng.choice([p for p in squad if p != player])
            eid += 1
            events.append(Event(eid, t_sec // 60, t_sec % 60, team, player, "pass", round(x, 1), round(y, 1),
                                round(nx, 1), round(ny, 1), "success" if ok else "intercepted",
                                {"receiver": receiver if ok else None, "distance_m": round(dist * 1.05, 1),
                                 "difficulty": difficulty, "ball_speed_kmh": round(rng.uniform(25, 85), 1)}))
            if not ok:
                break
            x, y, player = nx, ny, receiver
        else:
            # chain ended by tackle
            opp = teams[1 - possessing]
            eid += 1
            events.append(Event(eid, t_sec // 60, t_sec % 60, opp, rng.choice(CLUBS[opp]), "tackle",
                                round(100 - x, 1), round(100 - y, 1), outcome="won"))
        possessing = 1 - possessing
        eid += 1
        events.append(Event(eid, t_sec // 60, t_sec % 60, teams[possessing], "", "possession_change", 50, 50))
    return {"meta": {"seed": seed, "home": teams[0], "away": teams[1], "venue": "Synthetic Stadium",
                     "final_score": score, "synthetic": True},
            "events": [asdict(e) for e in events]}

def stream(match: dict):
    """Yield events one at a time, like a live feed."""
    yield from match["events"]

if __name__ == "__main__":
    import sys
    print(json.dumps(generate_match(int(sys.argv[1]) if len(sys.argv) > 1 else 7), indent=1))
