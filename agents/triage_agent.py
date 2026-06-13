"""
Triage Agent — TerraSignal
Assesses commune-level multi-hazard risk and recommends actions.
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv

from agents.cosmos_helper import get_latest_agent_event, write_agent_event
from agents.foundry_client import get_tracer

load_dotenv()

_tracer = get_tracer()


def _decision_from_score(score: float) -> str:
    if score >= 0.75:
        return "EVACUATE NOW"
    if score >= 0.45:
        return "SHELTER IN PLACE"
    return "STANDBY"


def _classification(max_score: float) -> str:
    if max_score >= 0.85:
        return "critical"
    if max_score >= 0.70:
        return "major"
    if max_score >= 0.55:
        return "moderate"
    return "minor"


def run_once():
    alert = get_latest_agent_event("pulse_signal")
    if not alert:
        return None

    last_triage = get_latest_agent_event("risk_brief")
    if last_triage and last_triage.get("source_alert_id") == alert["id"]:
        return None

    communes = alert.get("communes", {})
    assessments = []

    with _tracer.start_as_current_span("riskweaver.assess") as span:
        for commune_id, c in communes.items():
            # weighted multi-hazard risk model (deterministic, explainable)
            score = (
                c.get("flood_risk", 0.0) * 0.38
                + c.get("storm_risk", 0.0) * 0.22
                + c.get("landslide_risk", 0.0) * 0.12
                + c.get("road_disruption", 0.0) * 0.14
                + c.get("power_outage", 0.0) * 0.09
                + c.get("vulnerability_index", 0.0) * 0.05
            )
            decision = _decision_from_score(score)
            assessments.append(
                {
                    "commune_id": commune_id,
                    "commune_name": c.get("name", commune_id),
                    "risk_score": round(score, 3),
                    "decision": decision,
                    "priority": 1 if decision == "EVACUATE NOW" else 2 if decision == "SHELTER IN PLACE" else 3,
                }
            )

        assessments.sort(key=lambda x: x["risk_score"], reverse=True)
        max_score = assessments[0]["risk_score"] if assessments else 0.0
        classification = _classification(max_score)

        span.set_attribute("classification", classification)
        span.set_attribute("max_risk_score", max_score)

    triage_event = {
        "id": str(uuid.uuid4()),
        "event_type": "risk_brief",
        "tick": alert.get("tick", 0),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source_alert_id": alert["id"],
        "classification": classification,
        "commune_assessments": assessments,
        "priority_communes": [c["commune_id"] for c in assessments if c["priority"] == 1],
        "standby_communes": [c["commune_id"] for c in assessments if c["priority"] == 3],
        "reasoning": "Risk score combines flood, storm, landslide, road, power, and vulnerability signals.",
        "needs_resource_allocation": True,
    }

    write_agent_event(triage_event)
    return triage_event


def run(interval_seconds: int = 5):
    while True:
        try:
            run_once()
        except Exception as e:
            print(f"[Triage Agent] Error: {e}")
        time.sleep(interval_seconds)


if __name__ == "__main__":
    run()
