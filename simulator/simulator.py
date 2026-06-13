"""
TerraSignal synthetic simulator.
Generates commune-level multi-hazard snapshots with synthetic data only.
"""

from __future__ import annotations

import math
import os
import time
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv

from agents.cosmos_helper import clear_local_events, write_agent_event

load_dotenv()

_RISK_MULTIPLIER = float(os.environ.get("DEMO_RISK_MULTIPLIER", "1.0"))

COMMUNES = {
    "COM-001": {"name": "Northbank", "population": 42000, "vulnerability_index": 0.62},
    "COM-002": {"name": "Riverside", "population": 68000, "vulnerability_index": 0.74},
    "COM-003": {"name": "Highplain", "population": 31000, "vulnerability_index": 0.41},
    "COM-004": {"name": "Eastport", "population": 55000, "vulnerability_index": 0.66},
    "COM-005": {"name": "Meadowline", "population": 26000, "vulnerability_index": 0.37},
}


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, v))


def _risk_curve(tick: int, phase: float, amplitude: float, bias: float) -> float:
    base = math.sin((tick / 6.0) + phase) * amplitude + bias
    return _clamp(base)


def build_snapshot(tick: int) -> dict:
    communes = {}
    max_risk = 0.0

    for i, (cid, c) in enumerate(COMMUNES.items()):
        flood = _risk_curve(tick, phase=0.35 * i, amplitude=0.28, bias=0.42)
        storm = _risk_curve(tick, phase=0.52 * i + 0.4, amplitude=0.24, bias=0.38)
        landslide = _risk_curve(tick, phase=0.4 * i + 0.2, amplitude=0.18, bias=0.22)
        road = _risk_curve(tick, phase=0.6 * i + 0.1, amplitude=0.22, bias=0.30)
        power = _risk_curve(tick, phase=0.45 * i + 0.3, amplitude=0.20, bias=0.25)

        base_compound = flood * 0.38 + storm * 0.22 + landslide * 0.12 + road * 0.14 + power * 0.09 + c["vulnerability_index"] * 0.05
        # Demo multiplier helps surface high-severity states quickly in short presentations.
        compound = _clamp(base_compound * _RISK_MULTIPLIER)
        max_risk = max(max_risk, compound)

        if compound >= 0.75:
            status = "evacuate"
        elif compound >= 0.45:
            status = "shelter"
        else:
            status = "standby"

        communes[cid] = {
            "name": c["name"],
            "population": c["population"],
            "vulnerability_index": c["vulnerability_index"],
            "flood_risk": round(flood, 3),
            "storm_risk": round(storm, 3),
            "landslide_risk": round(landslide, 3),
            "road_disruption": round(road, 3),
            "power_outage": round(power, 3),
            "status": status,
        }

    severity = 1
    if max_risk >= 0.35:
        severity = 2
    if max_risk >= 0.50:
        severity = 3
    if max_risk >= 0.68:
        severity = 4
    if max_risk >= 0.82:
        severity = 5

    return {
        "id": str(uuid.uuid4()),
        "event_type": "hazard_snapshot",
        "tick": tick,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "city": os.environ.get("CITY_NAME", "Houston"),
        "system": "TerraSignal",
        "compound_risk": round(max_risk, 3),
        "severity": severity,
        "communes": communes,
        "affected_communes": [cid for cid, v in communes.items() if v["status"] != "standby"],
        "resources": {
            "responder_teams": 18,
            "ambulances": 24,
            "evac_buses": 32,
            "mobile_generators": 10,
        },
        "weather": {
            "rain_mm_per_hour": round(18 + max_risk * 55, 1),
            "wind_kph": round(22 + max_risk * 38, 1),
            "temperature_c": 13,
        },
    }


def run():
    interval = int(os.environ.get("SIMULATION_INTERVAL_SECONDS", "4"))
    reset_on_start = os.environ.get("RESET_LOCAL_LOG_ON_START", "true").lower() == "true"

    if reset_on_start:
        clear_local_events()

    print("TerraSignal simulator started")
    tick = 0
    while True:
        snapshot = build_snapshot(tick)
        write_agent_event(snapshot)
        print(
            f"Tick {tick:03d} | Severity {snapshot['severity']}/5 | "
            f"Peak risk {snapshot['compound_risk']} | "
            f"Affected communes: {snapshot['affected_communes'] or 'none'}"
        )
        tick += 1
        time.sleep(interval)


if __name__ == "__main__":
    run()
