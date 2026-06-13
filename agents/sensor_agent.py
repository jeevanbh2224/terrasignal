"""
Sensor Agent — TerraSignal
Reads latest simulator snapshot and emits sensor alerts for downstream agents.
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv

from agents.cosmos_helper import get_latest_snapshot, write_agent_event
from agents.foundry_client import get_tracer

load_dotenv()

_tracer = get_tracer()
_last_processed_tick = -1


def run_once():
    global _last_processed_tick

    with _tracer.start_as_current_span("pulsescout.capture") as span:
        snapshot = get_latest_snapshot()
        if not snapshot:
            return None

        tick = snapshot.get("tick", -1)
        if tick == _last_processed_tick:
            return None
        _last_processed_tick = tick

        span.set_attribute("tick", tick)
        span.set_attribute("severity", snapshot.get("severity", 1))

        alert = {
            "id": str(uuid.uuid4()),
            "event_type": "pulse_signal",
            "tick": tick,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "severity": snapshot.get("severity", 1),
            "compound_risk": snapshot.get("compound_risk", 0.0),
            "affected_communes": snapshot.get("affected_communes", []),
            "communes": snapshot.get("communes", {}),
            "weather": snapshot.get("weather", {}),
            "needs_triage": True,
            "source_snapshot_id": snapshot["id"],
        }

        write_agent_event(alert)
        return alert


def run(interval_seconds: int = 4):
    while True:
        try:
            run_once()
        except Exception as e:
            print(f"[Sensor Agent] Error: {e}")
        time.sleep(interval_seconds)


if __name__ == "__main__":
    run()
