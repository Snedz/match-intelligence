"""A Model Context Protocol server over the synthetic match state.

The five-stage pipeline is already an agent graph with one shared match state.
This module publishes that state to any MCP client — Claude Desktop, Copilot,
an agent framework, or `curl` — so a judge (or an agent) can interrogate the
match the same way the studio does, instead of only reading a screen.

It is the one hero technology from the challenge brief this entry can carry
without an Azure account: MCP is the integration surface, and it runs
offline, with no key and no network call.

Why it is hand-rolled rather than built on the `mcp` SDK: the install path a
judge takes is `pip install -r requirements.txt` and then `python -m pytest -q`.
A new dependency on that path is a new way for the entry to fail before it is
seen, so the server speaks JSON-RPC 2.0 over stdio directly and adds nothing
to the requirements. The wire format is the standard one:
newline-delimited JSON-RPC, `initialize`, `tools/list`, `tools/call`.

    python -m itg.mcp            # speak MCP on stdio
    python -m itg.mcp --demo     # run one scripted exchange and print it
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from itg.agents import data_agent, qa_agent
from itg.generator import generate_match, stream
from itg.pipeline import fabricated_claim

SERVER_NAME = "mission-winning-match-intelligence"
SERVER_VERSION = "1.0.0"

#: Protocol versions this server understands. It answers with the client's
#: version when it is one of these, and with the oldest one otherwise.
SUPPORTED_PROTOCOLS = ("2024-11-05", "2025-03-26", "2025-06-18")
DEFAULT_PROTOCOL = "2024-11-05"


# --------------------------------------------------------------------------
# The state the tools read
# --------------------------------------------------------------------------

_STATE_CACHE: dict = {}


def _match_state(seed: int) -> tuple[dict, dict]:
    """(meta, shared match state) for a seed. Deterministic, so it is cached."""
    key = ("state", seed)
    if key not in _STATE_CACHE:
        match = generate_match(seed)
        state = data_agent.ingest(stream(match))
        state["players"] = match["players"]
        _STATE_CACHE[key] = (match["meta"], state)
    return _STATE_CACHE[key]


def _pipeline(seed: int, inject: bool = False) -> dict:
    """The full five-stage run. Cached per (seed, inject)."""
    key = ("pipeline", seed, inject)
    if key not in _STATE_CACHE:
        from itg.pipeline import run  # imported late: keeps import cost off the CLI

        _STATE_CACHE[key] = run(seed=seed, inject_bad_claim=inject)
    return _STATE_CACHE[key]


# --------------------------------------------------------------------------
# Tools
# --------------------------------------------------------------------------

TOOLS = [
    {
        "name": "get_match_state",
        "description": (
            "The shared match state: competition, venue, the two teams, the score "
            "line, how many events were ingested, and the squad. All synthetic."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"seed": {"type": "integer", "description": "Match seed (default 7).", "default": 7}},
            "additionalProperties": False,
        },
    },
    {
        "name": "get_key_moments",
        "description": (
            "The key moments the pipeline detected, with the reason each one "
            "matters and the machine-readable claims that back it."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "seed": {"type": "integer", "description": "Match seed (default 7).", "default": 7},
                "limit": {"type": "integer", "description": "How many moments to return (default 6).", "default": 6},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_win_probability",
        "description": (
            "The win chance (home / draw / away) at a given minute, and the "
            "factual cause of the swing that produced it."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "seed": {"type": "integer", "description": "Match seed (default 7).", "default": 7},
                "minute": {"type": "integer", "description": "Minute to report at (default 45).", "default": 45},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "verify_claim",
        "description": (
            "Check a sentence about the match against match state. Returns "
            "accepted or rejected with the specific reasons. This is the QA "
            "guardrail, exposed: nothing reaches a viewer without passing it."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "seed": {"type": "integer", "description": "Match seed (default 7).", "default": 7},
                "claim": {"type": "string", "description": "The sentence to check."},
            },
            "required": ["claim"],
            "additionalProperties": False,
        },
    },
    {
        "name": "verify_overlay_claims",
        "description": (
            "Recompute every numeric claim on every on-screen overlay card from "
            "the match state, and report any that do not match. This is the "
            "check that runs before a card is ever shown."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"seed": {"type": "integer", "description": "Match seed (default 7).", "default": 7}},
            "additionalProperties": False,
        },
    },
    {
        "name": "get_agent_trace",
        "description": (
            "The multi-agent trace: which agent ran, in which order, who handed "
            "off to whom, how long each took, and whether it was accepted, "
            "rejected or fell back."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "seed": {"type": "integer", "description": "Match seed (default 7).", "default": 7},
                "inject": {
                    "type": "boolean",
                    "description": "Inject a fabricated claim so the rejection and the recovery are in the trace.",
                    "default": False,
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_player_profile",
        "description": (
            "One player's record for the match: team, position, distance covered, "
            "top and average speed, carries and synthetic xT."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "seed": {"type": "integer", "description": "Match seed (default 7).", "default": 7},
                "player": {"type": "string", "description": "Player name, e.g. Lindqvist."},
            },
            "required": ["player"],
            "additionalProperties": False,
        },
    },
]


def _tool_get_match_state(args: dict) -> dict:
    seed = int(args.get("seed", 7))
    meta, state = _match_state(seed)
    home, away = meta["home"], meta["away"]
    return {
        "synthetic": True,
        "competition": meta["competition"],
        "venue": meta["venue"],
        "date": meta["date"],
        "home": home,
        "away": away,
        "score": meta["final_score"],
        "events_ingested": len(state.get("timeline") or []),
        "players": sorted((state.get("players") or {}).keys()),
        "note": "All clubs, players, venues and events are fictional and generated by this project.",
    }


def _tool_get_key_moments(args: dict) -> dict:
    seed = int(args.get("seed", 7))
    limit = int(args.get("limit", 6))
    out = _pipeline(seed)
    moments = []
    for moment in out["moments"][: max(0, limit)]:
        moments.append({
            "minute": moment["minute"],
            "team": moment["team"],
            "player": moment.get("player") or None,
            "kind": moment["kind"],
            "why": moment.get("why"),
            "claims": moment.get("claims") or [],
        })
    return {"seed": seed, "count": len(moments), "moments": moments}


def _tool_get_win_probability(args: dict) -> dict:
    seed = int(args.get("seed", 7))
    minute = int(args.get("minute", 45))
    out = _pipeline(seed)
    row = None
    for candidate in out["winprob"]:
        if candidate["minute"] <= minute:
            row = candidate
        else:
            break
    if row is None:
        row = out["winprob"][0]
    return {
        "seed": seed,
        "at_minute": row["minute"],
        "score": row["score"],
        "xg": row["xg"],
        "p_home": row["p_home"],
        "p_draw": row["p_draw"],
        "p_away": row["p_away"],
        "why": row.get("why"),
        "claims": row.get("claims") or [],
    }


def _tool_verify_claim(args: dict) -> dict:
    seed = int(args.get("seed", 7))
    claim = str(args.get("claim", ""))
    meta, state = _match_state(seed)
    verdict = qa_agent.check(meta, claim, state)
    return {
        "seed": seed,
        "claim": claim,
        "accepted": bool(verdict["ok"]),
        "issues": list(verdict["issues"]),
        "how": "the QA agent recomputed the claim from match state, it did not read it and judge it",
    }


def _tool_verify_overlay_claims(args: dict) -> dict:
    seed = int(args.get("seed", 7))
    out = _pipeline(seed)
    _, state = _match_state(seed)
    checked = 0
    problems = []
    for card in out["overlays"]:
        claims = card.get("claims") or []
        if not claims:
            continue
        checked += len(claims)
        verdict = qa_agent.verify_claims(state, claims)
        for issue in verdict["issues"]:
            problems.append({"card_at_seconds": card["t"], "card_type": card["type"], "issue": issue})
    return {
        "seed": seed,
        "cards_checked": len(out["overlays"]),
        "claims_recomputed": checked,
        "all_claims_match_state": not problems,
        "problems": problems,
    }


def _tool_get_agent_trace(args: dict) -> dict:
    seed = int(args.get("seed", 7))
    inject = bool(args.get("inject", False))
    out = _pipeline(seed, inject=inject)
    return {
        "seed": seed,
        "injected_claim": out["injected_claim"],
        "recovered": out["recovered"],
        "steps": out["trace"],
        "note": "'from' is the handoff: each agent names its predecessor.",
    }


def _tool_get_player_profile(args: dict) -> dict:
    seed = int(args.get("seed", 7))
    name = str(args.get("player", ""))
    _, state = _match_state(seed)
    players = state.get("players") or {}
    if name not in players:
        return {"seed": seed, "player": name, "found": False, "squad": sorted(players.keys())}
    record = dict(players[name])
    events = [event for event in (state.get("timeline") or []) if event.get("player") == name]
    kinds = {}
    for event in events:
        kinds[event.get("type")] = kinds.get(event.get("type"), 0) + 1
    record.update({
        "seed": seed,
        "player": name,
        "found": True,
        "events": len(events),
        "event_kinds": kinds,
    })
    return record


HANDLERS = {
    "get_match_state": _tool_get_match_state,
    "get_key_moments": _tool_get_key_moments,
    "get_win_probability": _tool_get_win_probability,
    "verify_claim": _tool_verify_claim,
    "verify_overlay_claims": _tool_verify_overlay_claims,
    "get_agent_trace": _tool_get_agent_trace,
    "get_player_profile": _tool_get_player_profile,
}


def call_tool(name: str, arguments: dict) -> dict:
    """Run one tool. Raises ValueError for an unknown tool or bad arguments."""
    handler = HANDLERS.get(name)
    if handler is None:
        raise ValueError("unknown tool: %s" % name)
    return handler(arguments or {})


# --------------------------------------------------------------------------
# The protocol
# --------------------------------------------------------------------------

def _result(request_id, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def handle_message(message: dict) -> dict | None:
    """Handle one JSON-RPC message. Returns None for notifications."""
    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params") or {}

    if method == "initialize":
        version = params.get("protocolVersion")
        if version not in SUPPORTED_PROTOCOLS:
            version = DEFAULT_PROTOCOL
        return _result(request_id, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "instructions": (
                "Match intelligence for a synthetic football match. Every number "
                "here is recomputed from match state; verify_claim is the "
                "guardrail that would reject a fabricated statement."
            ),
        })

    if method in ("notifications/initialized", "initialized"):
        return None

    if method == "ping":
        return _result(request_id, {})

    if method == "tools/list":
        return _result(request_id, {"tools": TOOLS})

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        try:
            payload = call_tool(name, arguments)
        except ValueError as exc:
            return _result(request_id, {
                "content": [{"type": "text", "text": str(exc)}],
                "isError": True,
            })
        except Exception as exc:  # a tool failure is reported, not fatal
            return _result(request_id, {
                "content": [{"type": "text", "text": "%s: %s" % (type(exc).__name__, exc)}],
                "isError": True,
            })
        return _result(request_id, {
            "content": [{"type": "text", "text": json.dumps(payload, indent=2, ensure_ascii=False)}],
            "isError": False,
        })

    if request_id is None:
        return None
    return _error(request_id, -32601, "method not found: %s" % method)


def serve(input_stream=None, output_stream=None) -> None:
    """Read JSON-RPC messages from stdin and write the answers to stdout."""
    input_stream = input_stream if input_stream is not None else sys.stdin
    output_stream = output_stream if output_stream is not None else sys.stdout
    for line in input_stream:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            output_stream.write(json.dumps(_error(None, -32700, "parse error: %s" % exc)) + "\n")
            output_stream.flush()
            continue
        response = handle_message(message)
        if response is not None:
            output_stream.write(json.dumps(response, ensure_ascii=False) + "\n")
            output_stream.flush()


DEMO_SCRIPT = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "demo", "version": "1"}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_win_probability", "arguments": {"seed": 7, "minute": 15}}},
    {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "verify_claim", "arguments": {"seed": 7, "claim": "Harbor City FC 0-2 Northgate United. Win chance 99%->1% on 14 high-xG chances under 223 pressures."}}},
    {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "get_agent_trace", "arguments": {"seed": 7, "inject": True}}},
]


def demo(output_stream=None) -> None:
    """One scripted exchange over the real protocol path, printed for a reader."""
    import io

    output_stream = output_stream if output_stream is not None else sys.stdout
    stream_in = io.StringIO("\n".join(json.dumps(m) for m in DEMO_SCRIPT) + "\n")
    replies = io.StringIO()
    serve(stream_in, replies)
    sent = {message.get("id"): message for message in DEMO_SCRIPT if message.get("id") is not None}
    for line in replies.getvalue().splitlines():
        reply = json.loads(line)
        request = sent.get(reply.get("id"))
        output_stream.write("-> %s\n" % json.dumps(request, ensure_ascii=False)[:300])
        output_stream.write("<- %s\n\n" % json.dumps(reply, ensure_ascii=False)[:1200])


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="MCP server over the synthetic match state")
    parser.add_argument("--demo", action="store_true", help="run one scripted exchange and print it")
    parser.add_argument("--list-tools", action="store_true", help="print the tool schemas and exit")
    args = parser.parse_args(argv)
    if args.list_tools:
        json.dump(TOOLS, sys.stdout, indent=2)
        sys.stdout.write("\n")
        return
    if args.demo:
        demo()
        return
    serve()


if __name__ == "__main__":
    main()
