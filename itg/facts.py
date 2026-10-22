"""Shared match-state queries for explainers and the QA agent.

Window kinds:
- "clock": (minute_from, minute_to] on the continuous match clock (minute + second/60).
  This is the slice between two win-probability snapshots.
- "minute": integer event minutes from minute_from through minute_to, inclusive.
  This is the slice used by momentum and pressure-bin explainers.
"""
from __future__ import annotations

HIGH_XG = 0.15
SUSTAINED_PRESS = 4


def iter_window(state: dict, t0: float | None, t1: float | None, window: str | None):
    timeline = state.get("timeline") or []
    if window is None:
        yield from timeline
        return
    if window == "clock":
        for event in timeline:
            t = event["minute"] + event.get("second", 0) / 60.0
            if t0 < t <= t1:
                yield event
        return
    if window == "minute":
        for event in timeline:
            if t0 <= event["minute"] <= t1:
                yield event
        return
    raise ValueError(f"unknown window: {window}")


def count_high_xg(state, team, t0, t1, window, threshold: float = HIGH_XG) -> int:
    n = 0
    for event in iter_window(state, t0, t1, window):
        if event.get("type") != "shot":
            continue
        if team is not None and event.get("team") != team:
            continue
        if float((event.get("extra") or {}).get("xg", 0)) >= threshold:
            n += 1
    return n


def count_pressures(state, team, t0, t1, window) -> int:
    n = 0
    for event in iter_window(state, t0, t1, window):
        if event.get("type") != "pressure":
            continue
        if team is not None and event.get("team") != team:
            continue
        n += 1
    return n


def xg_added(state, team, t0, t1, window) -> float:
    total = 0.0
    for event in iter_window(state, t0, t1, window):
        if event.get("type") != "shot":
            continue
        if team is not None and event.get("team") != team:
            continue
        total += float((event.get("extra") or {}).get("xg", 0))
    return round(total, 2)


def xt_sum(state, team, t0, t1, window) -> float:
    """Net synthetic xT on successful passes and carries in the window."""
    total = 0.0
    for event in iter_window(state, t0, t1, window):
        if team is not None and event.get("team") != team:
            continue
        if event.get("type") not in ("pass", "carry"):
            continue
        if event.get("outcome") != "success":
            continue
        total += float((event.get("extra") or {}).get("xt_delta", 0))
    return total


def score_at(state, home: str, away: str, minute: float) -> list[int]:
    h = a = 0
    for event in state.get("timeline") or []:
        if event.get("type") != "goal":
            continue
        t = event["minute"] + event.get("second", 0) / 60.0
        if t > minute:
            continue
        if event.get("team") == home:
            h += 1
        elif event.get("team") == away:
            a += 1
    return [h, a]
