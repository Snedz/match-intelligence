"""Tests for the Microsoft Agent Framework graph workflow and the Foundry text path.

Everything here runs offline: no Azure account, no API key, no network. The
Foundry path is exercised through a fake chat client injected with monkeypatch,
so no request can leave the machine.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from itg import llm, pipeline, workflow

# The graph itself needs the Microsoft Agent Framework. These tests are skipped
# when it is not installed; the rest of this file covers the degraded path,
# which is the path a machine without the package actually takes.
needs_graph = pytest.mark.skipif(
    not workflow.available(),
    reason="the Microsoft Agent Framework is not installed",
)


ROOT = Path(__file__).resolve().parents[1]


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

class _FakeResponse:
    """Stands in for an AgentResponse. str() looks like a repr on purpose."""

    def __init__(self, text):
        self._text = text

    @property
    def text(self):
        return self._text

    def __str__(self):
        return f"<AgentResponse messages=[Message(text={self._text!r})]>"


def _fake_foundry(monkeypatch, text="MODEL TEXT", error=None, calls=None):
    """Point itg.llm at a fake Foundry client. No network call is possible."""
    import agent_framework
    import agent_framework.foundry
    import azure.identity

    class FakeClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class FakeAgent:
        def __init__(self, client=None, instructions=None, name=None, **kwargs):
            self.client = client
            self.instructions = instructions
            if calls is not None:
                calls.append({"client": client, "instructions": instructions})

        async def run(self, messages, **kwargs):
            if error is not None:
                raise error
            return _FakeResponse(text)

    monkeypatch.setattr(agent_framework, "Agent", FakeAgent)
    monkeypatch.setattr(agent_framework.foundry, "FoundryChatClient", FakeClient)
    monkeypatch.setattr(azure.identity, "AzureCliCredential", lambda *a, **k: object())
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://example.invalid/projects/offline")
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    # any HTTP attempt from the model path fails loudly
    monkeypatch.setattr("urllib.request.urlopen", _no_network)


def _no_network(*args, **kwargs):
    raise AssertionError("the offline tests must not open a connection")


def _trace_agents(result):
    return [row["agent"] for row in result["trace"]]


def _strip_timing(row):
    return {key: value for key, value in row.items() if key != "ms"}


# --------------------------------------------------------------------------- #
# the workflow against the hand-rolled orchestrator
# --------------------------------------------------------------------------- #

@needs_graph
def test_workflow_matches_pipeline_output():
    for seed, persona, language in ((7, "fan", "en"), (3, "analyst", "es"), (11, "fan", "fr")):
        expected = pipeline.run(seed=seed, persona=persona, language=language)
        actual = workflow.run(seed=seed, persona=persona, language=language)
        assert actual["qa"] == expected["qa"], (seed, persona, language)
        assert actual["story"] == expected["story"], (seed, persona, language)
        assert actual["overlays"] == expected["overlays"], (seed, persona, language)
        assert len(actual["overlays"]) == len(expected["overlays"])
        assert [card["type"] for card in actual["overlays"]] == [card["type"] for card in expected["overlays"]]
        assert actual["moments"] == expected["moments"]
        assert actual["winprob"] == expected["winprob"]
        assert actual["meta"] == expected["meta"]
        assert actual["players"] == expected["players"]
        assert actual["persona"] == expected["persona"]
        assert actual["language"] == expected["language"]
        assert actual["recovered"] == expected["recovered"]
        assert actual["injected_claim"] == expected["injected_claim"]


@needs_graph
def test_workflow_trace_has_the_same_agent_order():
    expected = pipeline.run(seed=7, persona="fan", language="en")
    actual = workflow.run(seed=7, persona="fan", language="en")
    assert _trace_agents(actual) == _trace_agents(expected) == ["Data", "Analysis", "WinProb", "Story", "QA"]
    for wanted, got in zip(expected["trace"][1:], actual["trace"][1:]):
        assert _strip_timing(got) == _strip_timing(wanted)
    # the one documented difference: the trace says which orchestrator ran it
    assert actual["trace"][0]["from"] == "workflow"
    assert expected["trace"][0]["from"] is None
    assert {key: value for key, value in _strip_timing(actual["trace"][0]).items() if key != "from"} == {
        key: value for key, value in _strip_timing(expected["trace"][0]).items() if key != "from"
    }
    assert actual["orchestrator"] == "workflow"


@needs_graph
def test_qa_retry_edge_routes_back_to_story():
    result = workflow.run(seed=7, persona="fan", language="en", inject_bad_claim=True)
    agents = _trace_agents(result)
    assert agents == ["Data", "Analysis", "WinProb", "Story", "QA", "Story", "QA"]
    story_rows = [row for row in result["trace"] if row["agent"] == "Story"]
    assert len(story_rows) == 2
    assert story_rows[0]["status"] == "injected"
    assert story_rows[1]["status"] == "template_fallback"
    assert story_rows[1]["from"] == "QA"
    assert result["recovered"] is True
    assert result["qa"]["ok"] is True
    assert result["injected_claim"]
    # the recovered recap is the offline template, without the fabricated claim
    assert result["injected_claim"] not in result["story"]
    assert result["story"] == pipeline.run(seed=7, persona="fan", language="en",
                                            inject_bad_claim=True)["story"]


@needs_graph
def test_workflow_returns_the_pipeline_result_shape():
    result = workflow.run(seed=7, persona="fan", language="en")
    for key in ("meta", "players", "moments", "winprob", "story", "qa", "overlays",
                "persona", "language", "trace", "recovered", "injected_claim"):
        assert key in result, key


@needs_graph
def test_workflow_cli_emits_the_pipeline_json_shape():
    proc = subprocess.run(
        [sys.executable, "-m", "itg.workflow", "--seed", "7", "--persona", "fan", "--language", "en"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["qa"]["ok"]
    assert data["orchestrator"] == "workflow"
    assert [row["agent"] for row in data["trace"]] == ["Data", "Analysis", "WinProb", "Story", "QA"]
    pipeline_proc = subprocess.run(
        [sys.executable, "-m", "itg.pipeline", "--seed", "7", "--persona", "fan", "--language", "en"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert pipeline_proc.returncode == 0, pipeline_proc.stderr
    reference = json.loads(pipeline_proc.stdout)
    assert data["story"] == reference["story"]
    assert data["qa"] == reference["qa"]
    assert [row["agent"] for row in reference["trace"]] == [row["agent"] for row in data["trace"]]


# --------------------------------------------------------------------------- #
# the degraded path
# --------------------------------------------------------------------------- #

def test_unavailable_workflow_does_not_claim_success(monkeypatch):
    monkeypatch.setattr(workflow, "AGENT_FRAMEWORK_ERROR",
                        "ModuleNotFoundError: No module named 'agent_framework'")
    assert workflow.available() is False
    assert "agent_framework" in workflow.unavailable_reason()
    with pytest.raises(workflow.WorkflowUnavailable) as excinfo:
        workflow.run(seed=7)
    assert "agent_framework" in str(excinfo.value)
    with pytest.raises(workflow.WorkflowUnavailable):
        workflow.build_workflow()


def test_selected_workflow_raises_when_the_package_is_missing(monkeypatch):
    monkeypatch.setattr(workflow, "AGENT_FRAMEWORK_ERROR", "ModuleNotFoundError: missing")
    monkeypatch.setenv("ITG_ORCHESTRATOR", "workflow")
    with pytest.raises(workflow.WorkflowUnavailable):
        workflow.run_selected(seed=7)


def test_module_imports_without_the_agent_framework(tmp_path):
    """A machine with no agent_framework installed must still import itg.workflow."""
    blocker = tmp_path / "agent_framework.py"
    blocker.write_text("raise ImportError('agent_framework is not installed here')\n")
    env = {"PYTHONPATH": str(tmp_path), "PATH": "/usr/bin:/bin"}
    proc = subprocess.run(
        [sys.executable, "-c",
         "import itg.workflow as w; print(w.available()); print(w.unavailable_reason())"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False, env=env,
    )
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout.strip().splitlines()
    assert out[0] == "False"
    assert "agent_framework" in out[1]
    assert "Traceback" not in proc.stderr


# --------------------------------------------------------------------------- #
# orchestrator selection
# --------------------------------------------------------------------------- #

def test_orchestrator_defaults_to_the_graph_when_it_is_installed(monkeypatch):
    monkeypatch.delenv("ITG_ORCHESTRATOR", raising=False)
    expected = "workflow" if workflow.available() else "pipeline"
    assert workflow.select_orchestrator() == expected
    result = workflow.run_selected(seed=7, persona="fan", language="en")
    assert result["orchestrator"] == expected
    # The invariant that matters: whichever orchestrator runs, the answer is
    # the same answer. The graph is an implementation detail, not a change of
    # what the agent says.
    assert result["story"] == pipeline.run(seed=7, persona="fan", language="en")["story"]
    assert result["qa"]["ok"] == pipeline.run(seed=7, persona="fan", language="en")["qa"]["ok"]


@needs_graph
def test_orchestrator_can_be_switched_to_the_workflow(monkeypatch):
    monkeypatch.setenv("ITG_ORCHESTRATOR", "workflow")
    assert workflow.select_orchestrator() == "workflow"
    result = workflow.run_selected(seed=7, persona="fan", language="en")
    assert result["orchestrator"] == "workflow"
    assert result["story"] == pipeline.run(seed=7, persona="fan", language="en")["story"]


def test_unknown_orchestrator_is_rejected(monkeypatch):
    monkeypatch.setenv("ITG_ORCHESTRATOR", "magic")
    with pytest.raises(ValueError):
        workflow.select_orchestrator()


# --------------------------------------------------------------------------- #
# the Foundry path in itg/llm.py
# --------------------------------------------------------------------------- #

@needs_graph
def test_foundry_text_is_extracted_not_stringified(monkeypatch):
    calls = []
    _fake_foundry(monkeypatch, text="MODEL TEXT", calls=calls)
    result = llm.complete("be brief", "write a recap", "FALLBACK TEXT")
    assert result == "MODEL TEXT"
    assert "AgentResponse" not in result
    assert "Message(" not in result
    assert "[fallback:" not in result
    assert llm.last_error() is None
    assert len(calls) == 1


@needs_graph
def test_foundry_failure_returns_the_fallback_byte_for_byte(monkeypatch):
    _fake_foundry(monkeypatch, error=RuntimeError("the model is unreachable"))
    fallback = "Harbor City FC 2-1 Northgate United. Win chance for Harbor City FC: 61%."
    result = llm.complete("be brief", "write a recap", fallback)
    assert result == fallback
    assert result.encode("utf-8") == fallback.encode("utf-8")
    assert "[fallback:" not in result
    assert "RuntimeError" not in result
    assert llm.last_error()["error"] == "RuntimeError"
    assert llm.last_error()["backend"] == "foundry"


@needs_graph
def test_foundry_empty_text_returns_the_fallback(monkeypatch):
    _fake_foundry(monkeypatch, text="   ")
    fallback = "offline recap"
    result = llm.complete("be brief", "write a recap", fallback)
    assert result == fallback
    assert llm.last_error() is not None


def test_offline_backend_returns_the_fallback_unchanged(monkeypatch):
    monkeypatch.delenv("FOUNDRY_PROJECT_ENDPOINT", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    assert llm.backend() == "offline"
    fallback = "offline recap"
    assert llm.complete("be brief", "write a recap", fallback) == fallback
    assert llm.last_error() is None


@needs_graph
def test_workflow_story_stage_is_the_only_model_caller(monkeypatch):
    """With a Foundry endpoint configured, the model answers the Story stage only."""
    calls = []
    model_text = "Harbor City FC 99-0 Northgate United. Betting odds were even money."
    _fake_foundry(monkeypatch, text=model_text, calls=calls)
    result = workflow.run(seed=7, persona="fan", language="en")
    assert calls, "the Story stage never reached the model"
    assert len(calls) == 1
    # the model text is rejected by QA, and the retry edge restores the template
    assert result["recovered"] is True
    assert result["qa"]["ok"] is True
    assert "99-0" not in result["story"]
    assert result["story"] == pipeline.run(seed=7, persona="fan", language="en")["story"]
