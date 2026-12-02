#!/usr/bin/env python3
"""Example cron gate: wake the agent only when something changed.

Hermes runs this before the job; print one JSON line:
  {"wakeAgent": true,  "context": "..."}   → the agent runs the job prompt with this context and posts to the group
  {"wakeAgent": false}                     → nothing happens (no model call)
"""
import json
import os
import urllib.request
from pathlib import Path

STATE = Path(__file__).resolve().parents[1] / "plugin-data" / "example_watch.json"
base = os.environ.get("EXAMPLE_API_BASE", "").rstrip("/")
try:
    now = json.loads(urllib.request.urlopen(base + "/status", timeout=20).read().decode())
except Exception as e:  # noqa: BLE001
    print(json.dumps({"wakeAgent": False, "reason": str(e)}))
    raise SystemExit
level = "danger" if now.get("value", 0) >= 95 else "warning" if now.get("value", 0) >= 80 else "ok"
STATE.parent.mkdir(parents=True, exist_ok=True)
before = json.loads(STATE.read_text()) if STATE.exists() else {}
STATE.write_text(json.dumps({"level": level}))
if level != before.get("level") and level != "ok":
    print(json.dumps({"wakeAgent": True, "context": f"Level changed {before.get('level', 'ok')} → {level}: {json.dumps(now)}"}))
else:
    print(json.dumps({"wakeAgent": False}))
