import pytest
from fastapi.testclient import TestClient

from itg.agents import data_agent, qa_agent
from itg.generator import generate_match
from itg.pipeline import fabricated_claim
from itg.web import app

pytest.importorskip("fastapi")


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_app_starts_and_serves_static_page(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "Mission Winning" in page.text
    assert "/static/app.js" in page.text
    assert "30×" in page.text
    script = client.get("/static/app.js")
    style = client.get("/static/app.css")
    assert script.status_code == 200 and "function load" in script.text
    assert style.status_code == 200 and ".pitch-wrap" in style.text
    assert "cdn." not in page.text.lower()
    assert 'src="http' not in page.text


def test_endpoints_return_overlay_win_prob_and_trace(client):
    overlay = client.get("/api/overlay", params={"seed": 7, "persona": "fan", "language": "en"})
    assert overlay.status_code == 200
    cards = overlay.json()
    assert cards["overlays"]
    assert all("t" in card and card["text"] for card in cards["overlays"])
    assert any(card["type"] == "win_prob" for card in cards["overlays"])
    assert cards["qa"]["ok"]

    chance = client.get("/api/win_prob", params={"seed": 7})
    assert chance.status_code == 200
    body = chance.json()
    assert body["winprob"] and body["win_prob"]
    for row in body["winprob"]:
        assert abs(row["p_home"] + row["p_draw"] + row["p_away"] - 1) < 1e-2
    assert all(card["type"] == "win_prob" and "p_home" in card for card in body["win_prob"])

    trace = client.get("/api/trace", params={"seed": 7})
    assert trace.status_code == 200
    steps = trace.json()["trace"]
    assert [step["agent"] for step in steps] == ["Data", "Analysis", "WinProb", "Story", "QA"]
    # The five stages form a chain: each step names the stage it came from.
    # The first step's origin depends on the orchestrator — None for the
    # dependency-free pipeline, "workflow" for the Agent Framework graph.
    origins = [step["from"] for step in steps]
    assert origins[1:] == ["Data", "Analysis", "WinProb", "Story"]
    assert origins[0] in (None, "workflow")
    assert all(step["status"] == "ok" and step["ms"] >= 0 for step in steps)

    match = client.get("/api/match", params={"seed": 7})
    assert match.status_code == 200
    payload = match.json()
    assert payload["speed"] == 30
    assert payload["duration_s"] == 90 * 60
    assert len(payload["roster"]) == 22
    times = [event["t"] for event in payload["events"]]
    assert len(times) > 100 and times == sorted(times)


def test_persona_language_and_favorite_change_output(client):
    fan = client.get("/api/overlay", params={"seed": 7, "persona": "fan", "language": "en"}).json()
    analyst = client.get("/api/overlay", params={"seed": 7, "persona": "analyst", "language": "en"}).json()
    spanish = client.get("/api/overlay", params={"seed": 7, "persona": "fan", "language": "es"}).json()
    french = client.get("/api/overlay", params={"seed": 7, "persona": "fan", "language": "fr"}).json()
    favorite = client.get("/api/overlay", params={
        "seed": 7, "persona": "fan", "language": "en", "favorite": "Okafor",
    }).json()
    assert fan["qa"]["ok"] and analyst["qa"]["ok"] and spanish["qa"]["ok"] and french["qa"]["ok"]
    assert fan["story"] != analyst["story"]
    assert "pass accuracy" in analyst["story"].lower()
    assert "pass accuracy" not in fan["story"].lower()
    assert fan["story"] != spanish["story"] != french["story"]
    assert "probabilidad de victoria" in spanish["story"].lower()
    assert "probabilité de victoire" in french["story"].lower()
    fan_cards = [card["text"] for card in fan["overlays"]]
    assert fan_cards != [card["text"] for card in spanish["overlays"]]
    assert fan_cards != [card["text"] for card in french["overlays"]]
    assert "Okafor" in favorite["story"] and favorite["story"] != fan["story"]
    assert favorite["qa"]["ok"]


def test_injected_bad_claim_is_rejected_and_recovered(client):
    match = generate_match(7)
    state = data_agent.ingest(match["events"])
    state["players"] = match["players"]
    claim = fabricated_claim(match["meta"], state)
    direct = qa_agent.check(match["meta"], claim, state)
    assert direct["ok"] is False
    assert "score mismatch" not in direct["issues"]
    assert any("high-xG" in issue or "pressure" in issue or "win chance" in issue for issue in direct["issues"])

    body = client.get("/api/trace", params={"seed": 7, "persona": "fan", "language": "en", "inject": 1}).json()
    assert body["injected_claim"] == claim
    assert body["injected_claim"] not in body["story"]
    assert body["qa"]["ok"] is True
    assert body["recovered"] is True
    steps = [(step["agent"], step["status"]) for step in body["trace"]]
    assert steps == [
        ("Data", "ok"),
        ("Analysis", "ok"),
        ("WinProb", "ok"),
        ("Story", "injected"),
        ("QA", "rejected"),
        ("Story", "template_fallback"),
        ("QA", "ok"),
    ]
    rejected = body["trace"][4]
    assert rejected["issues"]
    assert "score mismatch" not in rejected["issues"]
