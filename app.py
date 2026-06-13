"""
TerraSignal — FastAPI dashboard backend.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import threading

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()

app = FastAPI(title="TerraSignal")

BASE_DIR = os.path.dirname(__file__)
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "dashboard", "static")), name="static")
_HTML_PATH = os.path.join(BASE_DIR, "dashboard", "templates", "index.html")

_sim_proc: subprocess.Popen | None = None
_orch_thread: threading.Thread | None = None
_orchestrator = None


def _get_orchestrator():
    global _orchestrator
    if _orchestrator is None:
        from agents.orchestrator import get_orchestrator

        _orchestrator = get_orchestrator()
    return _orchestrator


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    with open(_HTML_PATH, "r", encoding="utf-8") as f:
        html = f.read()
    return HTMLResponse(content=html)


@app.get("/api/config")
async def get_config():
    return JSONResponse(
        content={
            "maps_key": os.environ.get("AZURE_MAPS_SUBSCRIPTION_KEY", ""),
            "city": os.environ.get("CITY_NAME", "Houston"),
            "app_name": os.environ.get("APP_NAME", "TerraSignal"),
        }
    )


@app.get("/api/state")
async def get_state():
    try:
        return JSONResponse(content=_get_orchestrator().get_system_state())
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)


@app.get("/api/events")
async def get_events():
    try:
        from agents.cosmos_helper import get_recent_events

        events = (
            get_recent_events("pulse_signal", 10)
            + get_recent_events("risk_brief", 10)
            + get_recent_events("deployment_plan", 10)
            + get_recent_events("civic_bulletin", 10)
        )
        events.sort(key=lambda x: (x.get("tick", 0), x.get("timestamp", "")), reverse=True)
        return JSONResponse(content=events[:30])
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)


@app.post("/api/start")
async def start_simulation():
    global _sim_proc, _orch_thread
    try:
        if _sim_proc is None or _sim_proc.poll() is not None:
            _sim_proc = subprocess.Popen([sys.executable, "-m", "simulator.simulator"], cwd=BASE_DIR)

        orch = _get_orchestrator()
        if not orch.running:
            _orch_thread = threading.Thread(target=orch.run, daemon=True)
            _orch_thread.start()

        return JSONResponse(content={"status": "started"})
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)


@app.post("/api/stop")
async def stop_simulation():
    global _sim_proc
    try:
        orch = _get_orchestrator()
        orch.stop()

        if _sim_proc and _sim_proc.poll() is None:
            _sim_proc.terminate()
            _sim_proc = None

        return JSONResponse(content={"status": "stopped"})
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)


@app.get("/api/scenarios")
async def list_scenarios():
    from agents.simulation_agent import SCENARIOS

    return JSONResponse(content=SCENARIOS)


@app.post("/api/whatif/{scenario_key}")
async def what_if(scenario_key: str):
    try:
        from agents.simulation_agent import run_scenario

        return JSONResponse(content=run_scenario(scenario_key))
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)


@app.post("/api/ask")
async def ask_knowledge(request: Request):
    try:
        body = await request.json()
        question = body.get("question", "").strip()
        if not question:
            return JSONResponse(content={"error": "question is required"}, status_code=400)
        return JSONResponse(content=_get_orchestrator().ask_knowledge(question))
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)


@app.post("/api/guardrail-test")
async def guardrail_test(request: Request):
    try:
        from agents.guardrails import check_text

        body = await request.json()
        text = body.get("text", "").strip()
        if not text:
            return JSONResponse(content={"error": "text is required"}, status_code=400)

        result = check_text(text, context="demo_guardrail")
        details = result.get("details", {})

        scores = {
            "Hate": 0,
            "Violence": 0,
            "Sexual": 0,
            "SelfHarm": 0,
        }
        if isinstance(details, dict):
            for key, value in details.items():
                if isinstance(value, int):
                    norm_key = str(key).strip().lower().replace("_", "")
                    if "hate" in norm_key:
                        scores["Hate"] = value
                    elif "violence" in norm_key:
                        scores["Violence"] = value
                    elif "sexual" in norm_key:
                        scores["Sexual"] = value
                    elif "selfharm" in norm_key:
                        scores["SelfHarm"] = value

        verdict = "PASS: Content is safe" if result.get("safe", True) else "BLOCK: Content failed policy checks"
        return JSONResponse(
            content={
                "safe": result.get("safe", True),
                "verdict": verdict,
                "scores": scores,
                "blocked_categories": result.get("blocked_categories", []),
                "details": details,
            }
        )
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)


@app.get("/api/stream")
async def stream(request: Request):
    async def event_generator():
        while True:
            if await request.is_disconnected():
                break
            try:
                yield f"data: {json.dumps(_get_orchestrator().get_system_state())}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
            await asyncio.sleep(3)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
