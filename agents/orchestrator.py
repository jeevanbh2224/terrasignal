"""
TerraSignal Orchestrator
Coordinates sensor -> triage -> resource -> comms with guardrail checks.
"""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone

from dotenv import load_dotenv

from agents.comms_agent import run_once as comms_run
from agents.cosmos_helper import get_latest_agent_event, get_latest_snapshot
from agents.foundry_client import enable_foundry_tracing, get_tracer
from agents.guardrails import check_text
from agents.knowledge_agent import answer as knowledge_answer
from agents.resource_agent import run_once as resource_run
from agents.sensor_agent import run_once as sensor_run
from agents.triage_agent import run_once as triage_run

load_dotenv()
enable_foundry_tracing()
_tracer = get_tracer()


class Orchestrator:
    def __init__(self):
        self.running = False
        self.interval = int(os.environ.get("SIMULATION_INTERVAL_SECONDS", "4"))
        self.event_log: list[dict] = []

    def log(self, agent: str, message: str, level: str = "info"):
        self.event_log.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "agent": agent,
                "message": message,
                "level": level,
            }
        )
        self.event_log = self.event_log[-120:]
        print(f"[Orchestrator][{agent}] {message}")

    def run_cycle(self):
        with _tracer.start_as_current_span("orchestrator.pipeline_cycle"):
            sensor = sensor_run()
            if sensor:
                self.log("PulseScout", f"Severity {sensor['severity']}/5 | affected communes: {sensor['affected_communes']}")

            triage = triage_run()
            if triage:
                self.log("RiskWeaver", f"{triage['classification'].upper()} | priority communes: {triage['priority_communes']}")

            resource = resource_run()
            if resource:
                self.log("FleetMind", f"Assignments created for {len(resource['commune_assignments'])} communes")
                if resource.get("conflicts_detected"):
                    self.log("FleetMind", f"Shortfalls detected: {len(resource['conflicts_detected'])}", "warning")

            comms = comms_run()
            if comms:
                safety = check_text(comms.get("alert_english", ""), context="comms_alert")
                if safety["safe"]:
                    self.log("BeaconWriter", f"Public guidance issued in {comms['languages_count']} languages")
                else:
                    self.log("AegisCheck", f"Alert blocked: {safety['blocked_categories']}", "error")

    def ask_knowledge(self, question: str) -> dict:
        return knowledge_answer(question)

    def get_system_state(self) -> dict:
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "snapshot": get_latest_snapshot(),
            "risk": get_latest_agent_event("risk_brief"),
            "deployment": get_latest_agent_event("deployment_plan"),
            "signal": get_latest_agent_event("pulse_signal"),
            "bulletin": get_latest_agent_event("civic_bulletin"),
            "event_log": self.event_log[-30:],
        }

    def run(self):
        self.running = True
        print("\n" + "=" * 58)
        print("  TERRASIGNAL — EARLY WARNING ORCHESTRATOR")
        print("=" * 58)
        print(f"Cycle interval: {self.interval}s")
        print("=" * 58 + "\n")

        while self.running:
            try:
                self.run_cycle()
            except Exception as e:
                self.log("Orchestrator", f"Cycle error: {e}", "error")
            time.sleep(self.interval)

    def stop(self):
        self.running = False


_orchestrator = Orchestrator()


def get_orchestrator() -> Orchestrator:
    return _orchestrator


def run():
    _orchestrator.run()


if __name__ == "__main__":
    run()
