"""Shared helpers for the teamwork plugin: who am I, who is on my team, and how to start a meeting."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def profile_home() -> Path:
    # <profile>/plugins/teamwork/core.py → <profile>
    return Path(__file__).resolve().parents[2]


def team() -> dict:
    try:
        return json.loads((profile_home() / "team.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"team": {}, "coordinator": {}, "agents": [], "meeting": {}}


def role() -> str:
    """'coordinator' or the agent id written by build.py into role.txt."""
    try:
        return (profile_home() / "role.txt").read_text(encoding="utf-8").strip() or "coordinator"
    except OSError:
        return "coordinator"


def is_coordinator() -> bool:
    return role() == "coordinator"


def agent_ids() -> list[str]:
    return [a["id"] for a in team().get("agents", [])]


def label(member: dict) -> str:
    """'🌊 Flood Agent (Banyu)'"""
    return f"{member.get('emoji', '')} {member.get('title', '')} ({member.get('name', '')})".strip()


def opener(topic: str) -> str:
    t = team().get("meeting", {}).get("opener") or "Alright team — let's go over {topic}. Please report on your area."
    return t.replace("{topic}", topic)


def start_meeting(topic: str, agents: list[str] | None = None, mode: str = "meeting", question: str = "",
                  with_opener: bool = True, source: str = "manual") -> bool:
    """Run scripts/meeting.py in the background (does not wait). Returns False if the script is missing."""
    script = profile_home() / "scripts" / "meeting.py"
    if not script.exists():
        return False
    cmd = [sys.executable, str(script), "--topic", topic, "--mode", mode, "--source", source]
    if agents:
        cmd += ["--agents", ",".join(agents)]
    if question:
        cmd += ["--question", question]
    if not with_opener:
        cmd.append("--no-opener")
    if os.environ.get("TEAMWORK_SYNC") == "1":  # tests
        subprocess.run(cmd, env=os.environ, timeout=900)
        return True
    log = profile_home() / "plugin-data" / "teamwork"
    log.mkdir(parents=True, exist_ok=True)
    with open(log / "meeting.log", "ab") as out:
        subprocess.Popen(cmd, stdout=out, stderr=out, stdin=subprocess.DEVNULL, start_new_session=True, env=os.environ)
    return True
