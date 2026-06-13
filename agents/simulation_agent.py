"""
Simulation Agent — TerraSignal what-if forecasts.
"""

from __future__ import annotations

from datetime import datetime, timezone

from agents.cosmos_helper import get_latest_agent_event
from agents.foundry_client import get_tracer

_tracer = get_tracer()

SCENARIOS = {
    "river_surge": "River surge expected in the next 45 minutes due to upstream discharge.",
    "bridge_blockage": "Primary evacuation bridge is blocked by debris and standing water.",
    "grid_trip": "Regional substation trip causes cascading power instability.",
    "compound_storm": "High-wind storm arrives during ongoing flood conditions.",
    "hospital_access_loss": "Main hospital access roads become intermittently inaccessible.",
}


MULTIPLIERS = {
    "river_surge": 1.18,
    "bridge_blockage": 1.12,
    "grid_trip": 1.10,
    "compound_storm": 1.22,
    "hospital_access_loss": 1.08,
}


def run_scenario(scenario_key: str) -> dict:
    scenario_text = SCENARIOS.get(scenario_key)
    if not scenario_text:
        return {"error": f"Unknown scenario: {scenario_key}"}

    triage = get_latest_agent_event("risk_brief")
    if not triage:
        return {"error": "No triage data available. Start simulation first."}

    communes = triage.get("commune_assessments", [])
    if not communes:
        return {"error": "No commune assessments found."}

    multiplier = MULTIPLIERS.get(scenario_key, 1.1)
    projected = []
    for c in communes:
        next_score = min(1.0, c["risk_score"] * multiplier)
        projected.append({
            "commune_id": c["commune_id"],
            "commune_name": c["commune_name"],
            "projected_score": round(next_score, 3),
        })

    projected.sort(key=lambda x: x["projected_score"], reverse=True)
    top = projected[0]

    with _tracer.start_as_current_span("futurecast.what_if") as span:
        span.set_attribute("scenario", scenario_key)
        span.set_attribute("top_projected_score", top["projected_score"])

    score = top["projected_score"]
    if score >= 0.85:
        pred = "CRITICAL"
    elif score >= 0.70:
        pred = "MAJOR"
    elif score >= 0.55:
        pred = "MODERATE"
    else:
        pred = "MINOR"

    return {
        "scenario": scenario_key,
        "scenario_description": scenario_text,
        "predicted_classification": pred,
        "predicted_peak_commune": top["commune_id"],
        "communes_at_risk": [c["commune_id"] for c in projected if c["projected_score"] >= 0.55],
        "time_to_crisis_peak_minutes": 30,
        "critical_actions": [
            "Pre-stage responder teams near highest risk commune.",
            "Broadcast commune-level guidance for mobility restrictions.",
            "Reserve 20% surge capacity for spillover incidents.",
        ],
        "reasoning": "Projection scales current commune risk with scenario-specific stress multipliers.",
        "computed_at": datetime.now(timezone.utc).isoformat(),
    }
