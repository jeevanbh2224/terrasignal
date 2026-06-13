"""
Resource Agent — TerraSignal
Allocates finite resources across communes based on triage priority.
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

RESOURCE_POOL = {
    "responder_teams": {"total": 18, "available": 18},
    "ambulances": {"total": 24, "available": 24},
    "evac_buses": {"total": 32, "available": 32},
    "mobile_generators": {"total": 10, "available": 10},
}


def _allocate_for_commune(decision: str, risk_score: float) -> dict:
    if decision == "EVACUATE NOW":
        return {
            "responder_teams": max(1, int(2 + risk_score * 3)),
            "ambulances": max(1, int(2 + risk_score * 4)),
            "evac_buses": max(1, int(3 + risk_score * 5)),
            "mobile_generators": 1,
        }
    if decision == "SHELTER IN PLACE":
        return {
            "responder_teams": 1,
            "ambulances": 1,
            "evac_buses": 1,
            "mobile_generators": 0,
        }
    return {
        "responder_teams": 0,
        "ambulances": 0,
        "evac_buses": 0,
        "mobile_generators": 0,
    }


def run_once():
    triage = get_latest_agent_event("risk_brief")
    if not triage:
        return None

    last_resource = get_latest_agent_event("deployment_plan")
    if last_resource and last_resource.get("source_triage_id") == triage["id"]:
        return None

    assignments = {}
    conflicts = []

    with _tracer.start_as_current_span("fleetmind.allocate") as span:
        for commune in triage.get("commune_assessments", []):
            requested = _allocate_for_commune(commune["decision"], commune["risk_score"])
            granted = {}
            for k, req in requested.items():
                avail = RESOURCE_POOL[k]["available"]
                use = min(req, avail)
                granted[k] = use
                RESOURCE_POOL[k]["available"] = max(0, avail - use)
                if use < req:
                    conflicts.append(f"{commune['commune_id']}: {k} shortfall ({req - use})")
            assignments[commune["commune_id"]] = granted

        span.set_attribute("conflicts_count", len(conflicts))

    resource_event = {
        "id": str(uuid.uuid4()),
        "event_type": "deployment_plan",
        "tick": triage.get("tick", 0),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source_triage_id": triage["id"],
        "classification": triage.get("classification", "minor"),
        "commune_assignments": assignments,
        "conflicts_detected": conflicts,
        "resource_pool_remaining": {k: v["available"] for k, v in RESOURCE_POOL.items()},
        "needs_comms_alert": True,
    }

    write_agent_event(resource_event)
    return resource_event


def run(interval_seconds: int = 5):
    while True:
        try:
            run_once()
        except Exception as e:
            print(f"[Resource Agent] Error: {e}")
        time.sleep(interval_seconds)


if __name__ == "__main__":
    run()
