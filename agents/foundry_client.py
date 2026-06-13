"""
Foundry/OpenAI client helpers.

Behavior:
- local mode: no external model calls required
- azure mode: uses Azure OpenAI if configured
- foundry mode: tries Foundry project OpenAI client first, then Azure OpenAI
"""

from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv

load_dotenv()

_openai_client: Any = None


def _mode() -> str:
    return os.environ.get("RUN_MODE", "local").strip().lower()


def get_tracer(name: str = "terrasignal"):
    from opentelemetry import trace

    return trace.get_tracer(name)


def get_openai_client():
    global _openai_client
    if _openai_client is not None:
        return _openai_client

    mode = _mode()
    if mode == "local":
        return None

    if mode == "foundry":
        try:
            from azure.ai.projects import AIProjectClient
            from azure.identity import DefaultAzureCredential

            endpoint = os.environ.get("AZURE_AI_PROJECT_ENDPOINT", "").strip()
            if endpoint:
                project_client = AIProjectClient(
                    endpoint=endpoint,
                    credential=DefaultAzureCredential(),
                )
                _openai_client = project_client.get_openai_client()
                print("[Foundry] OpenAI client via Foundry project endpoint")
                return _openai_client
        except Exception as e:
            print(f"[Foundry] Project client unavailable, falling back to Azure OpenAI: {e}")

    from openai import AzureOpenAI

    endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT", "").strip()
    key = os.environ.get("AZURE_OPENAI_API_KEY", "").strip()
    if not endpoint or not key:
        print("[Foundry] Azure OpenAI config missing; running deterministic local reasoning")
        return None

    _openai_client = AzureOpenAI(
        azure_endpoint=endpoint,
        api_key=key,
        api_version=os.environ.get("AZURE_OPENAI_API_VERSION", "2024-11-20"),
    )
    print("[Foundry] OpenAI client via Azure OpenAI endpoint")
    return _openai_client


def enable_foundry_tracing() -> None:
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SimpleSpanProcessor

        provider = TracerProvider()

        ai_conn = os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING", "").strip()
        if ai_conn:
            try:
                from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter

                exporter = AzureMonitorTraceExporter(connection_string=ai_conn)
                provider.add_span_processor(BatchSpanProcessor(exporter))
                trace.set_tracer_provider(provider)
                print("[Tracing] Azure Monitor exporter enabled")
                return
            except Exception as e:
                print(f"[Tracing] Azure Monitor exporter unavailable ({e}), using console exporter")

        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
        trace.set_tracer_provider(provider)
        print("[Tracing] Console exporter enabled")
    except Exception as e:
        print(f"[Tracing] setup skipped: {e}")
