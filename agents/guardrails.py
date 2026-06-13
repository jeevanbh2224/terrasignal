"""
Guardrails for TerraSignal outputs.
Defaults to local policy checks; optionally uses Azure Content Safety.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()


BLOCK_TERMS = [
    "panic now",
    "ignore responders",
    "violence",
]


def _local_policy(text: str) -> dict:
    lower = text.lower()
    blocked = [term for term in BLOCK_TERMS if term in lower]
    return {
        "safe": len(blocked) == 0,
        "blocked_categories": ["policy"] if blocked else [],
        "details": {"matched_terms": blocked},
    }


def _azure_check(text: str) -> dict | None:
    endpoint = os.environ.get("AZURE_CONTENT_SAFETY_ENDPOINT", "").strip()
    key = os.environ.get("AZURE_CONTENT_SAFETY_KEY", "").strip()
    if not endpoint or not key:
        return None

    try:
        from azure.ai.contentsafety import ContentSafetyClient
        from azure.ai.contentsafety.models import AnalyzeTextOptions
        from azure.core.credentials import AzureKeyCredential

        client = ContentSafetyClient(endpoint, AzureKeyCredential(key))
        resp = client.analyze_text(AnalyzeTextOptions(text=text[:5000]))
        blocked = []
        details = {}
        for item in resp.categories_analysis:
            category = item.category if isinstance(item.category, str) else item.category.value
            severity = item.severity
            details[category] = severity
            if severity >= 4:
                blocked.append(category)
        return {
            "safe": len(blocked) == 0,
            "blocked_categories": blocked,
            "details": details,
        }
    except Exception:
        return None


def check_text(text: str, context: str = "") -> dict:
    if not text or len(text.strip()) < 2:
        return {"safe": True, "blocked_categories": [], "details": {}}

    local_result = _local_policy(text)
    if not local_result["safe"]:
        return local_result

    azure = _azure_check(text)
    if azure is not None:
        return azure

    return local_result
