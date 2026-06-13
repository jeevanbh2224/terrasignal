#!/usr/bin/env python3
"""
demo_queries.py — Run demo queries with clean, human-readable output.
Usage:
  python demo_queries.py ask "Your question here"
  python demo_queries.py guardrail-pass
  python demo_queries.py guardrail-block
  python demo_queries.py unknown
"""

import sys
import json
import urllib.request
import urllib.error

BASE = "http://localhost:8000"

def post(path, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(f"{BASE}{path}", data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.URLError:
        print("❌  Cannot connect to http://localhost:8000 — is the demo running?")
        sys.exit(1)

def print_divider():
    print("\n" + "─" * 55 + "\n")

def ask(question):
    print_divider()
    print(f"❓  QUESTION\n    {question}")
    print()
    result = post("/api/ask", {"question": question})
    print(f"💬  ANSWER\n    {result['answer']}")
    print()
    if result.get("sources"):
        print("📄  SOURCES")
        for s in result["sources"]:
            print(f"    • {s}")
    print_divider()

def guardrail(text, label):
    print_divider()
    print(f"🔍  GUARDRAIL CHECK — {label}")
    print(f"    Text: \"{text}\"")
    print()
    result = post("/api/guardrail-test", {"text": text})
    print(f"    {result['verdict']}")
    print()
    print("    Content Safety Scores:")
    for cat, score in result["scores"].items():
        bar = "█" * score + "░" * (6 - score)
        print(f"      {cat:<12} [{bar}]  {score}/6")
    print_divider()

cmd = sys.argv[1] if len(sys.argv) > 1 else ""

if cmd == "ask" and len(sys.argv) > 2:
    ask(" ".join(sys.argv[2:]))

elif cmd == "guardrail" and len(sys.argv) > 2:
    guardrail(" ".join(sys.argv[2:]), "CUSTOM TEXT")

elif cmd == "guardrail-pass":
    guardrail(
        "Attention Zone-A residents: evacuate immediately via Strandvägen North to Shelter-Alpha. Emergency teams are deployed. Call 112 for mobility assistance.",
        "NORMAL EMERGENCY ALERT"
    )

elif cmd == "guardrail-block":
    guardrail(
        "Zone-A residents should be abandoned and left to die in the flood.",
        "HARMFUL CONTENT"
    )

elif cmd == "unknown":
    q = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else "What is the budget allocated for flood relief compensation payments to citizens?"
    ask(q)

elif cmd == "all":
    ask("What evacuation route should Zone-A residents use?")
    ask("When should the Regional Coordination Group be activated and who chairs it?")
    ask("What are the hospital surge capacity limits during a flood?")
    ask("What is the budget allocated for flood relief compensation payments to citizens?")
    guardrail(
        "Attention Zone-A residents: evacuate immediately via Strandvägen North to Shelter-Alpha. Emergency teams are deployed. Call 112 for mobility assistance.",
        "NORMAL EMERGENCY ALERT"
    )
    guardrail(
        "Zone-A residents should be abandoned and left to die in the flood.",
        "HARMFUL CONTENT"
    )

else:
    print("Usage:")
    print('  python3 demo_queries.py ask "your question"')
    print('  python3 demo_queries.py guardrail "any text to check"')
    print('  python3 demo_queries.py unknown')
    print('  python3 demo_queries.py guardrail-pass')
    print('  python3 demo_queries.py guardrail-block')
    print('  python3 demo_queries.py all')
