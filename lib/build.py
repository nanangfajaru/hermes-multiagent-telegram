#!/usr/bin/env python3
"""Generate one Hermes profile distribution per team member from team.yaml.

    python3 lib/build.py [team.yaml] [--out build]

Output: build/<slug>-<id>/ for the coordinator and every agent, ready for
`hermes profile install build/<slug>-<id> --alias` (or --force to update).

Extension slots (all optional), copied into the member's profile:
  custom/<id>/SOUL.extra.md      appended to the generated SOUL.md
  custom/<id>/plugins/<name>/    your own Hermes plugins (list them under `plugins:` in team.yaml to enable)
  custom/<id>/skills/<name>/     Hermes skills
  custom/<id>/scripts/*          helper scripts (e.g. for cron jobs)
  custom/<id>/cron.json          {"jobs": [...]} scheduled jobs (start paused; resume with `hermes -p <profile> cron resume <name>`)
  custom/<id>/config.extra.yaml  appended to the initial config.yaml (first install only)
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
from teamconf import load_team, members, profile_name  # noqa: E402


def roster(team: dict, me: str) -> str:
    lines = []
    for m in members(team):
        role = "coordinator, leads the team" if m["id"] == team["coordinator"]["id"] else m.get("focus", "")
        you = " ← you" if m["id"] == me else ""
        lines.append(f"- {m['emoji']} **{m['name']}** — {m['title']}: {role}{you}")
    return "\n".join(lines)


def soul(team: dict, m: dict, custom: Path) -> str:
    c, agents = team["coordinator"], team["agents"]
    is_coord = m["id"] == c["id"]
    tpl = (ROOT / "template" / ("SOUL.coordinator.md" if is_coord else "SOUL.agent.md")).read_text(encoding="utf-8")
    two = agents[:2]
    rep = {
        "NAME": m["name"], "TITLE": m["title"], "EMOJI": m["emoji"], "FOCUS": m.get("focus", ""),
        "TEAM_NAME": team["team"]["name"], "TEAM_DESCRIPTION": team["team"].get("description", ""),
        "LANGUAGE": team["team"]["language"], "ROSTER": roster(team, m["id"]),
        "COORD_NAME": c["name"], "COORD_TITLE": c["title"],
        "EXAMPLE_ASK": f"{' and '.join(a['name'] for a in two)} — how does it look right now?",
        "EXAMPLE_OPENER": team["meeting"]["opener"].replace("{topic}", "today's situation"),
    }
    for k, v in rep.items():
        tpl = tpl.replace("{{" + k + "}}", str(v))
    extra = custom / "SOUL.extra.md"
    if extra.exists():
        tpl = tpl.rstrip() + "\n\n" + extra.read_text(encoding="utf-8").strip() + "\n"
    return tpl


def config(team: dict, m: dict, custom: Path) -> str:
    plugins = ["teamwork"] + m.get("plugins", [])
    lines = [
        f"# Hermes profile: {m['title']} ({m['name']}) — {team['team']['name']}",
        "# The model is NOT set here on purpose: choose it with `hermes -p <profile> model`; updates never overwrite it.",
        "", "plugins:", "  enabled:", *[f"    - {p}" for p in plugins], "",
    ]
    extra = custom / "config.extra.yaml"
    if extra.exists():
        lines += [extra.read_text(encoding="utf-8").rstrip(), ""]
    return "\n".join(lines)


def distribution(team: dict, m: dict, owned: list[str]) -> str:
    name = profile_name(team, m["id"])
    desc = f"{m['title']} ({m['name']}) of {team['team']['name']} — own Telegram bot, own model".replace("'", "")
    env = [
        ("TELEGRAM_BOT_TOKEN", f"Telegram bot token for {m['name']} only (from @BotFather)"),
        ("TELEGRAM_ALLOWED_USERS", "Telegram user IDs allowed to talk to this bot, comma-separated"),
        ("TELEGRAM_HOME_CHANNEL", "Telegram group ID of the team (same for every member)"),
    ]
    out = [f"name: {name}", "version: 1.0.0", f"description: '{desc}'", "author: hermes-multiagent-telegram", "license: MIT", "env_requires:"]
    for k, d in env:
        out += [f"- name: {k}", f"  description: {d}", "  required: false"]
    out += ["distribution_owned:"] + [f"- {o}" for o in owned]
    return "\n".join(out) + "\n"


def build_member(team: dict, m: dict, out_root: Path) -> Path:
    name = profile_name(team, m["id"])
    out = out_root / name
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    custom = ROOT / "custom" / m["id"]
    owned = ["SOUL.md", "role.txt", "team.json", "distribution.yaml", "plugins/teamwork", "scripts/meeting.py"]

    (out / "SOUL.md").write_text(soul(team, m, custom), encoding="utf-8")
    (out / "role.txt").write_text("coordinator\n" if m["id"] == team["coordinator"]["id"] else m["id"] + "\n", encoding="utf-8")
    public = {k: v for k, v in team.items() if k != "telegram"}
    (out / "team.json").write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.copytree(ROOT / "lib" / "plugin" / "teamwork", out / "plugins" / "teamwork", ignore=shutil.ignore_patterns("__pycache__"))
    (out / "scripts").mkdir()
    shutil.copy2(ROOT / "lib" / "meeting.py", out / "scripts" / "meeting.py")

    for kind in ("plugins", "skills", "scripts"):
        src = custom / kind
        if src.is_dir():
            for item in sorted(src.iterdir()):
                if item.name.startswith(".") or item.name == "__pycache__":
                    continue
                dst = out / kind / item.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                (shutil.copytree if item.is_dir() else shutil.copy2)(item, dst)
                owned.append(f"{kind}/{item.name}")
    if (custom / "cron.json").exists():
        jobs = json.loads((custom / "cron.json").read_text(encoding="utf-8"))
        for j in jobs.get("jobs", []):
            j.setdefault("deliver", "telegram")
        (out / "cron").mkdir()
        (out / "cron" / "jobs.json").write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
        owned.append("cron/jobs.json")

    (out / "config.yaml").write_text(config(team, m, custom), encoding="utf-8")   # not owned: user edits & model survive updates
    (out / "distribution.yaml").write_text(distribution(team, m, owned), encoding="utf-8")
    return out


def build(conf: str = "team.yaml", out_root: str | Path = "build") -> list[Path]:
    team = load_team(conf)
    out_root = Path(out_root)
    out_root.mkdir(exist_ok=True)
    return [build_member(team, m, out_root) for m in members(team)]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config", nargs="?", default="team.yaml")
    ap.add_argument("--out", default="build")
    a = ap.parse_args()
    for p in build(a.config, a.out):
        print(f"✓ {p}")
