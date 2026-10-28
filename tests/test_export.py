"""Tests for the static export of the demo.

The export is the artifact a judge opens: a folder of files that work from any
static host, with no server, no key and no network. These tests pin the three
things that make that true -- the files exist, they are byte-identical between
builds, and nothing in them talks to a server.
"""
import json
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from itg import export

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_FILES = ("index.html", "app.css", "app.js", "data.json")

BANNED_STRINGS = (
    "login.microsoftonline.com",
    "premier league",
    "manchester",
    "arsenal",
    "chelsea",
    "liverpool",
    "tottenham",
    "barcelona",
)


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    """One export, reused by the tests that only read it."""
    out = tmp_path_factory.mktemp("exported")
    export.export(out)
    return out


def read(site: Path, name: str) -> str:
    return (site / name).read_text(encoding="utf-8")


def payloads(site: Path) -> dict:
    """The five variant payloads, reassembled from shared and variant chunks."""
    data = json.loads(read(site, "data.json"))
    out = {}
    for name, chunk in data["variants"].items():
        merged = dict(data["shared"])
        merged.update(chunk)
        out[name] = merged
    return out


def test_export_writes_the_expected_files(site):
    for name in EXPECTED_FILES:
        assert (site / name).is_file(), name
        assert (site / name).stat().st_size > 0
    assert (site / "app.css").read_bytes() == (export.STATIC_DIR / "app.css").read_bytes()


def test_export_is_byte_identical_between_builds(tmp_path):
    first, second = tmp_path / "one", tmp_path / "two"
    export.export(first)
    export.export(second)
    for name in EXPECTED_FILES:
        assert (first / name).read_bytes() == (second / name).read_bytes(), name


def test_generated_files_never_call_an_api_or_use_absolute_static_paths(site):
    for name in EXPECTED_FILES:
        text = read(site, name)
        assert "/api/" not in text, name
        assert "/static/" not in text, name
        assert "fetch(\"/api/" not in text, name
    script = read(site, "app.js")
    assert "/api/match" not in script
    assert "fetch(" not in script
    page = read(site, "index.html")
    assert 'href="app.css"' in page
    assert 'src="app.js"' in page


def test_five_variants_are_present_and_self_consistent(site):
    variants = payloads(site)
    assert set(variants) == {"default", "analyst", "es", "fr", "inject"}
    for name, payload in variants.items():
        assert payload["story"], name
        assert "qa" in payload and "ok" in payload["qa"], name
        assert payload["events"] and payload["roster"], name
        assert payload["duration_s"] == 90 * 60 and payload["speed"] == 30, name
        assert payload["trace"], name
        times = [event["t"] for event in payload["events"]]
        assert times == sorted(times), name
        assert payload["meta"]["competition"] == "Harbor Invitational", name

    assert variants["default"]["persona"] == "fan"
    assert variants["default"]["language"] == "en"
    assert variants["analyst"]["persona"] == "analyst"
    assert variants["analyst"]["story"] != variants["default"]["story"]
    assert "probabilidad de victoria" in variants["es"]["story"].lower()
    assert "probabilité de victoire" in variants["fr"]["story"].lower()
    assert variants["es"]["story"] != variants["fr"]["story"]


def test_inject_variant_rejects_the_fabricated_claim_and_recovers(site):
    """The real behaviour of the pipeline, not the assumed one.

    The pipeline re-runs QA after the template fallback, so the payload carries
    the *final* verdict (accepted) and recovered=True. The rejection itself is
    in the trace.
    """
    payload = payloads(site)["inject"]
    assert payload["injected_claim"], "the fabricated claim must be in the payload"
    assert payload["recovered"] is True
    assert payload["qa"]["ok"] is True
    assert payload["injected_claim"] not in payload["story"]

    steps = [(step["agent"], step["status"]) for step in payload["trace"]]
    assert steps == [
        ("Data", "ok"),
        ("Analysis", "ok"),
        ("WinProb", "ok"),
        ("Story", "injected"),
        ("QA", "rejected"),
        ("Story", "template_fallback"),
        ("QA", "ok"),
    ]
    rejected = payload["trace"][4]
    assert rejected["issues"]
    assert any("high-xG" in issue or "pressure" in issue for issue in rejected["issues"])


def test_generated_files_have_no_banned_strings(site):
    for name in EXPECTED_FILES:
        text = read(site, name).lower()
        for banned in BANNED_STRINGS:
            assert banned not in text, "%s contains %s" % (name, banned)


def test_export_runs_without_network(tmp_path, monkeypatch):
    """Any attempt to open a NETWORK socket fails the export.

    Local (AF_UNIX) sockets are allowed: asyncio's event loop opens a
    socketpair for its own self-pipe when it starts. That is not network
    traffic, and blocking it would fail the test for the wrong reason.
    """
    real_socket = socket.socket

    def blocked(*args, **kwargs):
        raise AssertionError("the export must not touch the network")

    def guarded(family=socket.AF_INET, *args, **kwargs):
        if family in (socket.AF_INET, socket.AF_INET6):
            raise AssertionError("the export must not touch the network")
        return real_socket(family, *args, **kwargs)

    monkeypatch.setattr(socket, "socket", guarded)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    out = tmp_path / "offline"
    files = export.export(out)
    assert set(files) == set(EXPECTED_FILES)


def test_export_forces_the_offline_template_path(monkeypatch):
    from itg import llm

    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://example.invalid")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.invalid")
    with export.offline_templates():
        assert llm.backend() == "offline"


def test_export_ignores_a_configured_model_endpoint(tmp_path, monkeypatch):
    """A machine with a model configured must still produce the same bytes."""
    clean = tmp_path / "clean"
    export.export(clean)
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://example.invalid")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.invalid")
    monkeypatch.setenv("LLM_API_KEY", "not-a-real-key")
    configured = tmp_path / "configured"
    export.export(configured)
    for name in EXPECTED_FILES:
        assert (clean / name).read_bytes() == (configured / name).read_bytes(), name


def test_cli_writes_the_site(tmp_path):
    out = tmp_path / "cli"
    proc = subprocess.run(
        [sys.executable, "-m", "itg.export", "--out", str(out)],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert proc.returncode == 0, proc.stderr
    for name in EXPECTED_FILES:
        assert (out / name).is_file(), name


def test_check_mode_reports_drift(tmp_path, site):
    assert export.main(["--check", "--out", str(site)]) == 0
    stale = tmp_path / "stale"
    stale.mkdir()
    (stale / "index.html").write_text("<html>old</html>", encoding="utf-8")
    assert export.main(["--check", "--out", str(stale)]) == 1


def test_the_exported_page_points_the_judge_at_the_rest_of_the_entry(site):
    """The demo URL is what a judge opens; it has to lead somewhere.

    The export carries the deck, the video and the repository next to it, and
    it is the only artifact that does, so the exported footer links to all
    three and names the MCP server.
    """
    html = (site / "index.html").read_text(encoding="utf-8")
    assert 'href="inside-the-game-demo.mp4"' in html
    assert 'href="inside-the-game-deck.pdf"' in html
    assert "github.com/Snedz/match-intelligence" in html
    assert "python -m itg.mcp --demo" in html
    assert "calibrated on" in html


def test_the_live_page_carries_no_dead_links():
    """The live app serves the app, not the deck or the video.

    Those links would 404 there, so only the export gets them.
    """
    live = (ROOT / "itg" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    assert 'href="inside-the-game-demo.mp4"' not in live
    assert 'href="inside-the-game-deck.pdf"' not in live
    assert "python -m itg.mcp --demo" not in live
