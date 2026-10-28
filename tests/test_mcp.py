"""The MCP server: the protocol, and the promise that it adds no dependency.

Two things are being tested here.

The first is the wire protocol: a judge (or an agent) connects over stdio, so
the handshake, the tool list and the tool calls have to behave like MCP.

The second is the reason this server is hand-rolled. The install path a judge
takes is `pip install -r requirements.txt`, and every dependency on that path
is another way for the entry to fail before anyone sees it. So the server
must not need the `mcp` SDK, and the requirements file must not have grown to
accommodate it. That is asserted, not assumed.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from itg import mcp

ROOT = Path(__file__).resolve().parents[1]


def _call(name, arguments=None):
    response = mcp.handle_message({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments or {}},
    })
    assert response["result"]["isError"] is False, response
    text = response["result"]["content"][0]["text"]
    return json.loads(text)


# --------------------------------------------------------------------------
# The protocol
# --------------------------------------------------------------------------

def test_initialize_advertises_tools_and_a_version():
    response = mcp.handle_message({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}},
    })
    result = response["result"]
    assert result["protocolVersion"] in mcp.SUPPORTED_PROTOCOLS
    assert "tools" in result["capabilities"]
    assert result["serverInfo"]["name"] == mcp.SERVER_NAME


def test_initialize_falls_back_to_a_version_it_knows():
    """A client asking for a version this server does not know still works."""
    response = mcp.handle_message({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "1999-01-01"},
    })
    assert response["result"]["protocolVersion"] == mcp.DEFAULT_PROTOCOL


def test_the_initialized_notification_gets_no_reply():
    """A notification has no id, so answering it would break the protocol."""
    assert mcp.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_unknown_method_is_an_error_not_a_crash():
    response = mcp.handle_message({"jsonrpc": "2.0", "id": 9, "method": "tools/teleport"})
    assert response["error"]["code"] == -32601


def test_malformed_json_is_reported_as_a_parse_error():
    import io

    replies = io.StringIO()
    mcp.serve(io.StringIO("{not json\n"), replies)
    reply = json.loads(replies.getvalue().strip())
    assert reply["error"]["code"] == -32700


def test_tools_list_has_a_schema_for_every_tool():
    response = mcp.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    tools = response["result"]["tools"]
    assert len(tools) >= 6
    names = set()
    for tool in tools:
        assert tool["name"] not in names, "duplicate tool name"
        names.add(tool["name"])
        assert tool["description"].strip()
        schema = tool["inputSchema"]
        assert schema["type"] == "object"
        assert isinstance(schema["properties"], dict)


def test_an_unknown_tool_is_reported_inside_the_result():
    """A tool error is a result with isError, not a protocol error."""
    response = mcp.handle_message({
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "get_nothing", "arguments": {}},
    })
    assert response["result"]["isError"] is True


# --------------------------------------------------------------------------
# The tools
# --------------------------------------------------------------------------

def test_match_state_is_synthetic_and_complete():
    state = _call("get_match_state", {"seed": 7})
    assert state["synthetic"] is True
    assert state["events_ingested"] > 1000
    assert state["home"] and state["away"]
    assert len(state["players"]) == 22


def test_key_moments_carry_a_reason_and_recomputable_claims():
    moments = _call("get_key_moments", {"seed": 7, "limit": 4})
    assert moments["count"] == 4
    for moment in moments["moments"]:
        assert moment["why"]
        assert moment["claims"], "a moment with no claims cannot be verified"


def test_win_probability_answers_with_the_factual_cause():
    row = _call("get_win_probability", {"seed": 7, "minute": 15})
    assert row["at_minute"] == 15
    assert row["why"]
    total = row["p_home"] + row["p_draw"] + row["p_away"]
    assert abs(total - 1.0) < 0.01


def test_verify_claim_rejects_a_fabricated_claim_with_reasons():
    """The guardrail, exposed as a tool. This is the whole point of it."""
    verdict = _call("verify_claim", {
        "seed": 7,
        "claim": "Harbor City FC 0-2 Northgate United. Win chance 99%->1% on 14 high-xG chances under 223 pressures.",
    })
    assert verdict["accepted"] is False
    assert verdict["issues"], "a rejection must say why"
    assert any("high-xG" in issue for issue in verdict["issues"])


def test_verify_claim_accepts_a_claim_that_is_in_the_match_state():
    """A guard that rejects everything is not a guard. It has to pass too."""
    meta, _ = mcp._match_state(7)
    home, away = meta["home"], meta["away"]
    score = meta["final_score"]
    truthful = "%s %d-%d %s." % (home, score[home], score[away], away)
    verdict = _call("verify_claim", {"seed": 7, "claim": truthful})
    assert verdict["accepted"] is True, verdict


def test_verify_overlay_claims_recomputes_every_card():
    """Every number on every card is recomputed from match state."""
    report = _call("verify_overlay_claims", {"seed": 7})
    assert report["cards_checked"] > 0
    assert report["claims_recomputed"] > 0
    assert report["all_claims_match_state"] is True, report["problems"]


def test_agent_trace_shows_the_handoffs_and_the_recovery():
    trace = _call("get_agent_trace", {"seed": 7, "inject": True})
    agents = [step["agent"] for step in trace["steps"]]
    assert agents[0] == "Data"
    assert "QA" in agents
    assert trace["recovered"] is True
    statuses = [step["status"] for step in trace["steps"]]
    assert "rejected" in statuses, "the injected claim must be rejected on the record"
    assert "template_fallback" in statuses
    # Every step after the first names the agent that handed over to it.
    for index, step in enumerate(trace["steps"]):
        if index == 0:
            assert step["from"] is None
        else:
            assert step["from"] == trace["steps"][index - 1]["agent"]


def test_player_profile_reports_the_numbers_the_brief_asks_for():
    profile = _call("get_player_profile", {"seed": 7, "player": "Lindqvist"})
    assert profile["found"] is True
    assert profile["team"]
    assert profile["distance_m"] > 0
    assert profile["max_speed_kmh"] > 0


def test_an_unknown_player_is_not_an_error():
    profile = _call("get_player_profile", {"seed": 7, "player": "Nobody"})
    assert profile["found"] is False
    assert "Okafor" in profile["squad"]


# --------------------------------------------------------------------------
# The promise: no new dependency on the judge's install path
# --------------------------------------------------------------------------

def test_the_server_adds_no_dependency_to_the_install_path():
    """No `mcp` SDK, and no new requirement line, was needed for this.

    The requirements file is what a judge runs. It grew only by the two HTTP
    client flavours starlette needs (see tests/test_requirements.py); this
    server must not have added to it.
    """
    declared = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "mcp" not in declared
    source = (ROOT / "itg" / "mcp.py").read_text(encoding="utf-8")
    assert "import mcp" not in source
    assert "from mcp" not in source


def test_the_server_runs_over_a_real_pipe():
    """The stdio path a client actually uses, end to end."""
    request = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "get_match_state", "arguments": {"seed": 7}},
    })
    completed = subprocess.run(
        [sys.executable, "-m", "itg.mcp"],
        input=request + "\n",
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        timeout=120,
    )
    assert completed.returncode == 0, completed.stderr
    reply = json.loads(completed.stdout.strip().splitlines()[0])
    assert reply["result"]["isError"] is False
    payload = json.loads(reply["result"]["content"][0]["text"])
    assert payload["synthetic"] is True


def test_the_demo_runs_offline():
    completed = subprocess.run(
        [sys.executable, "-m", "itg.mcp", "--demo"],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        timeout=180,
    )
    assert completed.returncode == 0, completed.stderr
    assert "tools/list" in completed.stdout
    assert "verify_claim" in completed.stdout
