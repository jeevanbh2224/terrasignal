"""
Knowledge Agent for TerraSignal.
Grounds responses using synthetic local protocols, optionally extended with Azure Search.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv

from agents.foundry_client import get_tracer

load_dotenv()
_tracer = get_tracer()

_LOCAL_PROTOCOL = Path(__file__).resolve().parent.parent / "knowledge" / "terrasignal_protocols.json"


def _search_config() -> tuple[str, str, str]:
    endpoint = os.environ.get("AZURE_SEARCH_ENDPOINT", "").strip()
    key = os.environ.get("AZURE_SEARCH_ADMIN_KEY", "").strip()
    index = os.environ.get("AZURE_SEARCH_INDEX_NAME", "terrasignal-knowledge").strip()
    return endpoint, key, index


def _search_docs(query: str, top: int = 3) -> list[dict]:
    endpoint, key, index = _search_config()
    if not endpoint or not key:
        return []

    try:
        from azure.core.credentials import AzureKeyCredential
        from azure.search.documents import SearchClient

        client = SearchClient(endpoint=endpoint, index_name=index, credential=AzureKeyCredential(key))
        results = client.search(search_text=query, top=top)

        docs: list[dict] = []
        for item in results:
            docs.append(
                {
                    "title": item.get("title", ""),
                    "source": item.get("source", "azure-search"),
                    "content": item.get("content", ""),
                }
            )
        return docs
    except Exception:
        return []


def _load_local_protocols() -> list[dict]:
    if not _LOCAL_PROTOCOL.exists():
        return [
            {
                "title": "Synthetic evacuation thresholds",
                "source": "terrasignal_protocols.json",
                "content": "Use EVACUATE NOW for commune risk >= 0.75, SHELTER IN PLACE for 0.45-0.74, STANDBY otherwise.",
            },
            {
                "title": "Synthetic resource reserve",
                "source": "terrasignal_protocols.json",
                "content": "Keep at least 20% responder teams in reserve for secondary incidents.",
            },
        ]

    data = json.loads(_LOCAL_PROTOCOL.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else []


def answer(question: str) -> dict:
    with _tracer.start_as_current_span("knowledge_agent.answer"):
        docs = _search_docs(question, top=4)
        retrieval_mode = "foundry_iq" if docs else "local_protocol"
        if not docs:
            docs = _load_local_protocols()

        q = question.lower()

        selected = []
        for d in docs:
            blob = f"{d.get('title', '')} {d.get('content', '')}".lower()
            if any(token in blob for token in q.split()[:6]):
                selected.append(d)

        if not selected:
            selected = docs[:1]

        excerpts = " ".join([d.get("content", "") for d in selected[:2]])
        sources = sorted({d.get("source", "synthetic") for d in selected})

        return {
            "question": question,
            "answer": f"Based on the approved synthetic TerraSignal protocols: {excerpts} [Source: {sources[0]}]",
            "sources": sources,
            "docs_used": len(selected[:2]),
            "retrieval_mode": retrieval_mode,
        }
