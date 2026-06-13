"""
Shared event store helper.

Supports two backends:
1) local mode (default): JSONL event log under data/events_local.jsonl
2) cosmos mode: Azure Cosmos DB using existing env vars
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from threading import Lock
from typing import Any

from dotenv import load_dotenv

load_dotenv()

_MODE = os.environ.get("EVENT_STORE_MODE", "local").strip().lower()
_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_LOCAL_FILE = Path(os.environ.get("LOCAL_EVENT_LOG", str(_DATA_DIR / "events_local.jsonl")))
_LOCK = Lock()

_client = None
_container = None


def _warn(message: str) -> None:
    print(f"[EventStore] {message}")


def _ensure_local_file() -> None:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not _LOCAL_FILE.exists():
        _LOCAL_FILE.touch()


def _read_local_events() -> list[dict[str, Any]]:
    _ensure_local_file()
    events: list[dict[str, Any]] = []
    with _LOCK:
        with _LOCAL_FILE.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return events


def _append_local_event(event: dict[str, Any]) -> None:
    _ensure_local_file()
    with _LOCK:
        with _LOCAL_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=True) + "\n")


def _get_container():
    global _client, _container
    if _container is not None:
        return _container

    try:
        from azure.cosmos import CosmosClient, PartitionKey

        _client = CosmosClient(
            url=os.environ["COSMOS_ENDPOINT"],
            credential=os.environ["COSMOS_KEY"],
        )
        db = _client.create_database_if_not_exists(os.environ["COSMOS_DATABASE_NAME"])
        _container = db.create_container_if_not_exists(
            id=os.environ["COSMOS_CONTAINER_NAME"],
            partition_key=PartitionKey(path="/event_type"),
        )
        return _container
    except Exception as exc:
        _warn(f"Cosmos backend unavailable, using local event log instead: {exc}")
        _container = None
        return None


def _query_cosmos(query: str) -> list[dict[str, Any]]:
    container = _get_container()
    if container is None:
        return []
    return list(container.query_items(query=query, enable_cross_partition_query=True))


def get_latest_snapshot() -> dict[str, Any] | None:
    if _MODE == "cosmos":
        try:
            items = _query_cosmos(
                """
                SELECT TOP 1 * FROM c
                WHERE c.event_type = 'hazard_snapshot'
                ORDER BY c._ts DESC
                """
            )
            if items:
                return items[0]
        except Exception as exc:
            _warn(f"Snapshot query failed, falling back to local events: {exc}")

    events = [e for e in _read_local_events() if e.get("event_type") == "hazard_snapshot"]
    if not events:
        return None
    return sorted(events, key=lambda x: x.get("tick", -1), reverse=True)[0]


def write_agent_event(event: dict[str, Any]) -> None:
    if _MODE == "cosmos":
        try:
            container = _get_container()
            if container is not None:
                container.upsert_item(event)
                return
        except Exception as exc:
            _warn(f"Write failed, falling back to local event log: {exc}")

    _append_local_event(event)


def get_latest_agent_event(event_type: str) -> dict[str, Any] | None:
    if _MODE == "cosmos":
        try:
            items = _query_cosmos(
                f"""
                SELECT TOP 1 * FROM c
                WHERE c.event_type = '{event_type}'
                ORDER BY c._ts DESC
                """
            )
            if items:
                return items[0]
        except Exception as exc:
            _warn(f"Event query failed for {event_type}, falling back to local events: {exc}")

    events = [e for e in _read_local_events() if e.get("event_type") == event_type]
    if not events:
        return None
    return sorted(events, key=lambda x: x.get("tick", -1), reverse=True)[0]


def get_recent_events(event_type: str, limit: int = 20) -> list[dict[str, Any]]:
    if _MODE == "cosmos":
        try:
            items = _query_cosmos(
                f"""
                SELECT TOP {limit} * FROM c
                WHERE c.event_type = '{event_type}'
                ORDER BY c._ts DESC
                """
            )
            if items:
                return items
        except Exception as exc:
            _warn(f"Recent event query failed for {event_type}, falling back to local events: {exc}")

    events = [e for e in _read_local_events() if e.get("event_type") == event_type]
    events = sorted(events, key=lambda x: x.get("tick", -1), reverse=True)
    return events[:limit]


def clear_local_events() -> None:
    if _MODE == "cosmos":
        return
    _ensure_local_file()
    with _LOCK:
        _LOCAL_FILE.write_text("", encoding="utf-8")
