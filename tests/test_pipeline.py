from itg.generator import generate_match
from itg.agents import data_agent, qa_agent
from itg.pipeline import run

def test_generator_deterministic_and_synthetic():
    a, b = generate_match(3), generate_match(3)
    assert a == b and a["meta"]["synthetic"]
    types = {e["type"] for e in a["events"]}
    assert {"pass", "shot", "pressure", "possession_change"} <= types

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
