"""
Comms Agent — TerraSignal
Publishes commune-level public guidance in multiple languages.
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

LANG_LABELS = {
    "en": "EN",
    "es": "ES",
    "fr": "FR",
    "ar": "AR",
    "hi": "HI",
    "sv": "SV",
}


def _translate_fallback(message_en: str, lang_code: str) -> str:
    # Local deterministic placeholders for demo mode; replace with Translator API when credentials are provided.
    if lang_code == "en":
        return message_en
    return f"[{LANG_LABELS.get(lang_code, lang_code)}] {message_en}"


def run_once():
    resource = get_latest_agent_event("deployment_plan")
    triage = get_latest_agent_event("risk_brief")
    if not resource or not triage:
        return None

    last_comms = get_latest_agent_event("civic_bulletin")
    if last_comms and last_comms.get("source_resource_id") == resource["id"]:
        return None

    highest = triage.get("commune_assessments", [{}])[0]
    commune_name = highest.get("commune_name", "the most impacted commune")
    decision = highest.get("decision", "STANDBY")

    alert_english = (
        f"TerraSignal update: {decision} for {commune_name}. "
        "Follow official responder guidance and avoid non-essential travel in impacted communes. "
        "More updates will follow every cycle."
    )

    with _tracer.start_as_current_span("beaconwriter.publish"):
        translations = {code: _translate_fallback(alert_english, code) for code in ["en", "es", "fr", "ar", "hi", "sv"]}

    comms_event = {
        "id": str(uuid.uuid4()),
        "event_type": "civic_bulletin",
        "tick": resource.get("tick", 0),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source_resource_id": resource["id"],
        "classification": resource.get("classification", "minor"),
        "alert_english": alert_english,
        "translations": translations,
        "languages_count": len(translations),
        "affected_communes": list(resource.get("commune_assignments", {}).keys()),
    }

    write_agent_event(comms_event)
    return comms_event


def run(interval_seconds: int = 5):
    while True:
        try:
            run_once()
        except Exception as e:
            print(f"[Comms Agent] Error: {e}")
        time.sleep(interval_seconds)


if __name__ == "__main__":
    run()
