"""Win-probability agent: live, calibrated, explainable home/draw/away probabilities.

Model (transparent, no black box):
  remaining goals for each side ~ Poisson(rate * minutes_left)
  rate = blend(prior rate from pre-match strength, observed xG-per-minute so far)
  P(home win) = P(score_home + G_home > score_away + G_away)
A single calibration knob (prior_weight, xg_scale) is fitted on training seeds and
checked on held-out seeds with Brier score and log-loss. All data is synthetic.
"""
from __future__ import annotations
import json, math, random, sys
from .generator import generate_match

MAXG = 10

def _pois(lam: float) -> list[float]:
    p = [math.exp(-lam)]
    for k in range(1, MAXG + 1):
        p.append(p[-1] * lam / k)
    return p

def outcome_probs(gh: int, ga: int, lam_h: float, lam_a: float) -> tuple[float, float, float]:
    ph, pa = _pois(lam_h), _pois(lam_a)
    h = d = a = 0.0
    for i, x in enumerate(ph):
        for j, y in enumerate(pa):
            diff = gh + i - (ga + j)
            if diff > 0: h += x * y
            elif diff == 0: d += x * y
            else: a += x * y
    s = h + d + a
    return h / s, d / s, a / s

def prior_rate(strength: float) -> float:
    """Goals per minute implied by pre-match strength (fitted to the generator)."""
    return max(0.002, 0.0126 * (strength / 0.5) ** 3.5)

class WinProbAgent:
    def __init__(self, strength=(0.55, 0.45), prior_weight=20.0, xg_scale=1.0):
        self.strength, self.k, self.xs = strength, prior_weight, xg_scale

    def at(self, events: list[dict], home: str, minute: float) -> dict:
        score = {"h": 0, "a": 0}; xg = {"h": 0.0, "a": 0.0}
        for e in events:
            if e["minute"] + e["second"] / 60 > minute: break
            side = "h" if e["team"] == home else "a"
            if e["type"] == "goal": score[side] += 1
            if e["type"] == "shot": xg[side] += e["extra"]["xg"]
        left = max(0.0, 90 - minute)
        lam = {}
        for i, side in enumerate("ha"):
            pr = prior_rate(self.strength[i])
            obs = self.xs * xg[side] / max(minute, 1e-9) if minute > 0 else pr
            w = minute / (minute + self.k)          # trust data more as the match goes on
            lam[side] = ((1 - w) * pr + w * obs) * left
        h, d, a = outcome_probs(score["h"], score["a"], lam["h"], lam["a"])
        return {"minute": minute, "score": [score["h"], score["a"]], "xg": [round(xg["h"], 2), round(xg["a"], 2)],
                "p_home": round(h, 4), "p_draw": round(d, 4), "p_away": round(a, 4)}

    def explain(self, prev: dict, cur: dict, home: str, away: str) -> str | None:
        dv = cur["p_home"] - prev["p_home"]
        if abs(dv) < 0.08: return None
        who = home if dv > 0 else away
        why = ("a goal" if cur["score"] != prev["score"] else
               f"xG swing {prev['xg']}→{cur['xg']}")
        return (f"{int(prev['minute'])}'→{int(cur['minute'])}': {home} win chance "
                f"{prev['p_home']:.0%}→{cur['p_home']:.0%}, tilted to {who} by {why}.")

def timeline(match: dict, strength, step=5, **kw) -> list[dict]:
    ag = WinProbAgent(strength, **kw); home, away = match["meta"]["home"], match["meta"]["away"]
    out, prev = [], None
    for m in range(0, 91, step):
        cur = ag.at(match["events"], home, m)
        cur["why"] = ag.explain(prev, cur, home, away) if prev else None
        out.append(cur); prev = cur
    return out

def _sample(n, seed0):
    rng = random.Random(seed0)
    for s in range(seed0, seed0 + n):
        sh = round(rng.uniform(0.38, 0.62), 3)
        st = (sh, round(1 - sh, 3))
        yield st, generate_match(s, st)

def score(matches, minutes=(0, 15, 30, 45, 60, 75, 85), **kw):
    brier = ll = 0.0; n = 0; bins = {}
    for st, m in matches:
        fs = m["meta"]["final_score"]; h, a = fs[m["meta"]["home"]], fs[m["meta"]["away"]]
        y = (1, 0, 0) if h > a else (0, 1, 0) if h == a else (0, 0, 1)
        ag = WinProbAgent(st, **kw)
        for mi in minutes:
            p = ag.at(m["events"], m["meta"]["home"], mi); pv = (p["p_home"], p["p_draw"], p["p_away"])
            brier += sum((pi - yi) ** 2 for pi, yi in zip(pv, y))
            ll -= math.log(max(1e-9, pv[y.index(1)])); n += 1
            b = min(9, int(pv[0] * 10)); c = bins.setdefault(b, [0, 0.0, 0]); c[0] += 1; c[1] += pv[0]; c[2] += y[0]
    rel = [{"bin": f"{b/10:.1f}-{(b+1)/10:.1f}", "n": c[0], "pred": round(c[1]/c[0], 3), "actual": round(c[2]/c[0], 3)}
           for b, c in sorted(bins.items())]
    return {"n": n, "brier": round(brier / n, 4), "logloss": round(ll / n, 4), "reliability": rel}

def backtest(train=300, test=300):
    tr = list(_sample(train, 1000)); te = list(_sample(test, 50000))
    grid = [(k, x) for k in (5, 10, 20, 40, 80) for x in (0.7, 0.85, 1.0, 1.15)]
    best = min(grid, key=lambda g: score(tr, prior_weight=g[0], xg_scale=g[1])["brier"])
    res = score(te, prior_weight=best[0], xg_scale=best[1])
    # baseline: a naive "score-only" model with no xG and no strength (uniform rates)
    base = score([((0.5, 0.5), m) for _, m in te], prior_weight=1e9)
    return {"fitted": {"prior_weight": best[0], "xg_scale": best[1]}, "test": res,
            "baseline_no_strength_no_xg": {k: base[k] for k in ("brier", "logloss")}}

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "backtest":
        print(json.dumps(backtest(), indent=1))
    else:
        st = (0.55, 0.45); m = generate_match(7, st)
        for r in timeline(m, st):
            bar = "█" * int(r["p_home"] * 30)
            print(f"{r['minute']:>3}' {r['score'][0]}-{r['score'][1]} H {r['p_home']:.0%} D {r['p_draw']:.0%} A {r['p_away']:.0%} {bar}")
            if r["why"]: print("     ↳", r["why"])
