# TerraSignal

TerraSignal is a multi-agent reasoning system for synthetic urban disaster response operations.

Important project note: this submission intentionally uses a non-learning use case. The team received organizer clarification that use cases are open, as long as the core Reasoning Agents requirements are met.

## Core Requirement Alignment

This project aligns to the Battle #2 core requirements as follows:

- Multi-agent reasoning and orchestration:
  - PulseScout agent captures latest synthetic field signal.
  - RiskWeaver agent performs explainable risk triage and prioritization.
  - FleetMind agent allocates constrained resources with conflict detection.
  - BeaconWriter agent generates multilingual operational guidance.
  - FutureCast runs scenario-based what-if forecasting.
  - AegisCheck guardrails moderate generated text.

- Grounded knowledge:
  - Knowledge answers are sourced from synthetic protocol documents in `knowledge/`.
  - Foundry IQ-style grounding is implemented with Azure AI Search-backed retrieval in runtime (`agents/knowledge_agent.py`).
  - Azure Search indexing/bootstrap is provided via `setup_search.py`.
  - Responses include cited source files.

- Semantic business understanding:
  - The pipeline reasons over structured operational entities: communes, risk scores, resources, decisions, and constraints.
  - Agent outputs are deterministic and explainable for auditability.

- Production-ready deployment patterns:
  - FastAPI service with live SSE stream for dashboard state.
  - Cloud-ready config via `.env` for Azure OpenAI/Foundry, Cosmos DB, Content Safety, and App Insights.
  - Resilient local fallback when cloud services are unavailable.
  - Integration checks in `verify_connections.py`.

- Synthetic-data-only policy:
  - Simulator generates synthetic events only.
  - No real customer data or PII is required for the demo.

## Architecture

The run loop is:

1. Simulator writes `hazard_snapshot` events.
2. Orchestrator runs agents in order.
3. Agents write typed events to event store.
4. API serves current state and history.
5. Dashboard consumes `/api/stream` and renders live updates.

## Event Brief Coverage Matrix

This project is aligned to the event document requirements, while using a non-learning scenario as allowed by organizer clarification embedded in the brief text.

- Multi-agent system and orchestration:
  - Implemented in `agents/orchestrator.py` with specialized agents and multi-step flow.
- Reasoning and multi-step decision making:
  - Deterministic, explainable scoring/allocation logic in `agents/triage_agent.py` and `agents/resource_agent.py`.
- Microsoft Foundry usage:
  - Foundry project endpoint and OpenAI client path in `agents/foundry_client.py`.
- At least one Microsoft IQ layer (core requirement):
  - Foundry IQ-aligned retrieval implemented using Azure AI Search index + runtime retrieval in `agents/knowledge_agent.py`.
- External tools/APIs:
  - Azure OpenAI/Foundry, Cosmos DB, Content Safety, App Insights, Maps, and Azure Search integrations.
- Synthetic-only data/documents:
  - Synthetic simulator events and synthetic knowledge docs only (`simulator/simulator.py`, `knowledge/`).
- Demoability and documentation:
  - Live dashboard + API endpoints in `app.py` and `dashboard/templates/index.html`.
  - Agent responsibilities, tools, and data sources documented here.
- Evaluations/observability/reliability extras:
  - Tests in `tests/` and `test_foundry.py`.
  - Tracing and telemetry setup in `agents/foundry_client.py`.
  - Guardrails in `agents/guardrails.py` and `/api/guardrail-test`.

## Quick Start

1. Create and activate virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. Configure environment:

```bash
cp .env.template .env
# Fill cloud values if needed
```

3. Start full demo:

```bash
./start_demo.sh
```

4. Open dashboard:

- http://localhost:8000

## API Endpoints

- `GET /api/config` - Runtime config summary.
- `GET /api/state` - Current orchestrated system state.
- `GET /api/events` - Recent typed events.
- `POST /api/start` - Start simulator + orchestrator pipeline.
- `POST /api/stop` - Stop simulator + orchestrator pipeline.
- `GET /api/scenarios` - Available what-if scenarios.
- `POST /api/whatif/{scenario_key}` - Run one scenario projection.
- `POST /api/ask` - Ask grounded knowledge question.
- `POST /api/guardrail-test` - Test moderation/guardrail verdict.
- `GET /api/stream` - SSE live state stream.

## Validation

Run tests:

```bash
pytest -q
```

## Security and Submission Hygiene

- Never commit `.env`.
- Rotate keys if credentials are exposed.
- Keep all demo data synthetic.
