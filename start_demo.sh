#!/bin/bash

cd "$(dirname "$0")" || exit 1
source venv/bin/activate

LOCK_DIR="/tmp/terrasignal_demo.lock"
if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  echo "Another TerraSignal demo session is already running."
  echo "Stop that session first (Ctrl+C) or remove stale lock: rmdir $LOCK_DIR"
  exit 1
fi

cleanup_lock() {
  rmdir "$LOCK_DIR" 2>/dev/null || true
}
trap cleanup_lock EXIT

echo "Starting TerraSignal demo..."
echo ""

# Kill any lingering processes from previous run
pkill -f "simulator.simulator" 2>/dev/null
pkill -f "agents.orchestrator" 2>/dev/null
pkill -f "uvicorn app:app --host 0.0.0.0 --port 8000" 2>/dev/null
sleep 2

# Ctrl+C kills the whole process group
trap 'echo ""; echo "Stopping all processes..."; kill 0; exit 0' INT TERM

# Start dashboard (log to file to keep terminal clean)
echo "[1/3] Starting dashboard on http://localhost:8000 ..."
python -m uvicorn app:app --host 0.0.0.0 --port 8000 >> logs/uvicorn.log 2>&1 &
UVICORN_PID=$!

# Wait until uvicorn is actually ready
for i in $(seq 1 10); do
  sleep 1
  if curl -s http://localhost:8000/api/config > /dev/null 2>&1; then
    echo "    ✅ Dashboard ready"
    break
  fi
  if [ $i -eq 10 ]; then
    echo "    ❌ Dashboard failed to start. Check logs/uvicorn.log"
    exit 1
  fi
done

# Start simulator
echo "[2/3] Starting TerraSignal simulator..."
python -m simulator.simulator >> logs/simulator.log 2>&1 &

# Wait for simulator to write first Cosmos DB tick
echo "[3/3] Waiting 8s for first data..."
sleep 8

# Start orchestrator (log to file to keep terminal clean)
python -m agents.orchestrator >> logs/orchestrator.log 2>&1 &

echo ""
echo "================================================"
echo "  ✅ All systems running!"
echo "  🌐 Dashboard: http://localhost:8000"
echo "  Press Ctrl+C to stop everything"
echo "================================================"
echo ""

wait
