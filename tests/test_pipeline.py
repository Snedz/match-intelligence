import json
import subprocess
import sys
from pathlib import Path

from itg import facts
from itg.agents import analysis_agent, data_agent, qa_agent
from itg.generator import generate_match, xt_value
from itg.pipeline import run
from itg.winprob import WinProbAgent, _sample, score, timeline

ROOT = Path(__file__).resolve().parents[1]


def test_generator_deterministic_and_synthetic():
    a, b = generate_match(3), generate_match(3)
    assert a == b and a["meta"]["synthetic"]
    assert a != generate_match(4)
    types = {e["type"] for e in a["events"]}
    assert {"pass", "shot", "pressure", "possession_change"} <= types


def test_generator_has_xt_carries_speed_and_metadata():
    match = generate_match(3)
    types = {e["type"] for e in match["events"]}
    assert "carry" in types
    carries = [e for e in match["events"] if e["type"] == "carry"]
    assert carries
    for event in carries:
        extra = event["extra"]
        assert {"xt_start", "xt_end", "xt_delta", "distance_m", "speed_kmh", "spadl"} <= set(extra)
        spadl = extra["spadl"]
        assert spadl["type_name"] == "dribble"
        assert 0 <= spadl["start_x"] <= 105
        assert 0 <= spadl["start_y"] <= 68
    passes = [e for e in match["events"] if e["type"] == "pass"]
    assert passes and "xt_delta" in passes[0]["extra"]
    assert passes[0]["extra"]["spadl"]["type_name"] == "pass"
    assert xt_value(90, 50) > xt_value(40, 50) > xt_value(40, 5)
    assert len(match["players"]) == 22
    for player in match["players"].values():
        assert 3_000 <= player["distance_m"] <= 16_000
        assert 5 <= player["max_speed_kmh"] <= 36
        assert abs(player["avg_speed_kmh"] - player["distance_m"] / (90 * 60) * 3.6) < 0.02
    meta = match["meta"]
    for key in ("match_id", "competition", "venue", "referee", "date", "kickoff_utc", "pitch_m"):
        assert meta[key]
    assert meta["competition"] == "Harbor Invitational"
    blob = json.dumps(match).lower()
    for banned in ("premier league", "manchester", "arsenal", "chelsea", "liverpool", "tottenham", "barcelona"):
        assert banned not in blob


def test_goals_match_score():
    m = generate_match(11)
    s = data_agent.ingest(m["events"])
    assert len(s["goals"]) == sum(m["meta"]["final_score"].values())


def test_pipeline_personas_differ_and_qa_passes():
    fan, analyst = run(persona="fan"), run(persona="analyst")
    assert fan["qa"]["ok"] and analyst["qa"]["ok"]
    assert fan["story"] != analyst["story"]
    assert all("t" in o for o in fan["overlays"])


def test_qa_catches_wrong_score():
    m = generate_match(5)["meta"]
    assert not qa_agent.check(m, "Harbor City FC 99-0 Northgate United")["ok"]


def test_winprob_sums_and_calibrates():
    m = generate_match(7, (0.55, 0.45))
    p = WinProbAgent((0.55, 0.45)).at(m["events"], m["meta"]["home"], 45)
    assert abs(p["p_home"] + p["p_draw"] + p["p_away"] - 1) < 1e-3
    r = score(list(_sample(40, 777)), prior_weight=80, xg_scale=0.7)
    assert r["brier"] < 0.40


def test_swing_reasons_match_state():
    match = generate_match(7, (0.55, 0.45))
    state = data_agent.ingest(match["events"])
    rows = [row for row in timeline(match, (0.55, 0.45), state=state) if row["why"]]
    assert rows
    for row in rows:
        checked = qa_agent.verify_claims(state, row["claims"])
        assert checked["ok"], checked
        assert "odds" not in row["why"].lower()
        assert "wager" not in row["why"].lower()
        assert f"{row['p_home']:.0%}" in row["why"]
    moments = analysis_agent.key_moments(state)
    kinds = {moment["kind"] for moment in moments}
    assert "momentum" in kinds and "pass_difficulty" in kinds
    for moment in moments:
        checked = qa_agent.verify_claims(state, moment["claims"])
        assert checked["ok"], (moment["kind"], checked)


def test_qa_rejects_fabricated_reason():
    match = generate_match(4)
    state = data_agent.ingest(match["events"])
    meta = match["meta"]
    home, away = meta["home"], meta["away"]
    hs, aws = meta["final_score"][home], meta["final_score"][away]
    high = facts.count_high_xg(state, None, None, None, None)
    presses = facts.count_pressures(state, None, None, None, None)
    story = (
        f"{home} {hs}-{aws} {away}. Win chance 99%→1% on {high + 5} high-xG chances "
        f"under {presses + 5} pressures."
    )
    checked = qa_agent.check(meta, story, state)
    assert not checked["ok"]
    assert "score mismatch" not in checked["issues"]
    assert any("high-xG" in issue or "pressure" in issue or "win chance" in issue for issue in checked["issues"])
    fake = [{
        "kind": "high_xg", "team": home, "count": high + 5,
        "minute_from": 0, "minute_to": 90, "window": "clock", "threshold": facts.HIGH_XG,
    }]
    assert not qa_agent.verify_claims(state, fake)["ok"]


def test_story_languages_personas_and_favorite():
    needles = {
        "en": "win chance",
        "es": "probabilidad de victoria",
        "fr": "probabilité de victoire",
    }
    stories = {}
    for lang, needle in needles.items():
        fan = run(seed=7, persona="fan", language=lang)
        analyst = run(seed=7, persona="analyst", language=lang)
        favorite = run(seed=7, persona="fan", language=lang, favorite_player="Okafor")
        assert fan["qa"]["ok"], (lang, fan["qa"], fan["story"])
        assert analyst["qa"]["ok"], (lang, analyst["qa"], analyst["story"])
        assert favorite["qa"]["ok"], (lang, favorite["qa"], favorite["story"])
        assert needle in fan["story"].lower()
        assert fan["story"] != analyst["story"]
        assert "Okafor" in favorite["story"] and favorite["story"] != fan["story"]
        stories[lang] = fan["story"]
        assert any(card["type"] == "win_prob" and card["text"] for card in fan["overlays"])
    assert len(set(stories.values())) == 3
    missing = run(seed=7, language="en", favorite_player="Not A Real Player")
    assert missing["qa"]["ok"]
    assert "not on the team sheet" in missing["story"].lower()
    en_analyst = run(seed=7, persona="analyst", language="en")["story"].lower()
    assert "pass accuracy" in en_analyst
    assert "pass accuracy" not in stories["en"].lower()


def test_cli_overlay_json_has_winprob_reasons():
    proc = subprocess.run(
        [sys.executable, "-m", "itg.pipeline", "--seed", "7", "--persona", "fan", "--language", "en"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    swings = [card for card in data["overlays"] if card["type"] == "win_prob"]
    assert swings
    assert all(card["text"] and card["claims"] for card in swings)
    assert data["qa"]["ok"]


def test_activation_link_is_not_in_the_tree():
    assert not (ROOT / "activation.txt").exists()
    assert "activation.txt" in (ROOT / ".gitignore").read_text()
    banned = "login.microsoftonline.com" + "/redeem"
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in {".git", ".venv", "__pycache__"} for part in path.parts):
            continue
        assert banned not in path.read_text(errors="ignore")
