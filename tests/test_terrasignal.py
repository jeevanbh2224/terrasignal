from agents.triage_agent import _decision_from_score
from agents.knowledge_agent import answer
from agents.simulation_agent import SCENARIOS


def test_decision_thresholds():
    assert _decision_from_score(0.80) == "EVACUATE NOW"
    assert _decision_from_score(0.60) == "SHELTER IN PLACE"
    assert _decision_from_score(0.20) == "STANDBY"


def test_scenarios_present():
    assert "river_surge" in SCENARIOS
    assert "compound_storm" in SCENARIOS


def test_knowledge_answer_has_sources_and_mode():
    result = answer("What are evacuation thresholds?")
    assert isinstance(result.get("answer"), str) and result["answer"]
    assert isinstance(result.get("sources"), list) and len(result["sources"]) >= 1
    assert result.get("retrieval_mode") in {"foundry_iq", "local_protocol"}
