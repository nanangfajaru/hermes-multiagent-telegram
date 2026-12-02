#!/usr/bin/env python3
"""Health check for the whole team. Never prints tokens.

    python3 lib/doctor.py [team.yaml]
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from teamconf import load_team, members, profile_name  # noqa: E402

TG = os.environ.get("TELEGRAM_API_BASE", "https://api.telegram.org").rstrip("/")


def read_env(path: Path) -> dict:
    out = {}
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip().removeprefix("export ").strip()] = v.split(" #")[0].strip().strip('"').strip("'")
    except OSError:
        pass
    return out


def bot_username(token: str) -> str | None:
    try:
        with urllib.request.urlopen(f"{TG}/bot{token}/getMe", timeout=15) as r:
            d = json.loads(r.read().decode())
            return d["result"]["username"] if d.get("ok") else None
    except Exception:  # noqa: BLE001
        return None


def check(conf: str = "team.yaml", profiles: Path | None = None, online: bool = True) -> list[str]:
    team = load_team(conf)
    profiles = profiles or Path.home() / ".hermes" / "profiles"
    problems, seen = [], {}
    if not shutil.which(os.environ.get("HERMES_BIN", "hermes")):
        problems.append("`hermes` is not on PATH (install Hermes, then open a new shell).")
    for m in members(team):
        name = profile_name(team, m["id"])
        p = profiles / name
        tag = f"{m['emoji']} {m['name']:<10} {name:<22}"
        if not (p / "role.txt").exists():
            print(f"✗ {tag} profile not installed → ./setup.sh")
            problems.append(f"{name} not installed")
            continue
        env = read_env(p / ".env")
        tok = env.get("TELEGRAM_BOT_TOKEN")
        if not tok:
            note = "no bot → the coordinator speaks for it" if m["id"] != team["coordinator"]["id"] else "NO BOT TOKEN (required)"
            print(f"{'•' if m['id'] != team['coordinator']['id'] else '✗'} {tag} {note}")
            if m["id"] == team["coordinator"]["id"]:
                problems.append("coordinator has no bot token")
            continue
        h = hashlib.sha256(tok.encode()).hexdigest()
        if h in seen:
            print(f"✗ {tag} SAME TOKEN as {seen[h]} → each profile needs its own bot")
            problems.append(f"{name} and {seen[h]} share a token")
            continue
        seen[h] = name
        user = bot_username(tok) if online else "(offline check)"
        missing = [k for k in ("TELEGRAM_HOME_CHANNEL", "TELEGRAM_ALLOWED_USERS") if not env.get(k)]
        if not user:
            print(f"✗ {tag} token rejected by Telegram (revoked or mistyped)")
            problems.append(f"{name} token invalid")
        else:
            print(f"✓ {tag} @{user}" + (f"  (missing {', '.join(missing)})" if missing else ""))
            if missing:
                problems.append(f"{name} missing {', '.join(missing)}")
    print("\nGateway: one host gateway serves every profile →  hermes gateway status")
    return problems


if __name__ == "__main__":
    probs = check(*(sys.argv[1:2] or ["team.yaml"]))
    print("\nAll good." if not probs else "\nProblems:\n- " + "\n- ".join(probs))
    sys.exit(1 if probs else 0)
