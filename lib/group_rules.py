#!/usr/bin/env python3
"""Who answers what in the Telegram group — writes a `telegram:` block into every installed profile's config.yaml.

  • greeting to everyone ("hi all", "morning team", "halo semua") → every bot replies briefly
  • a message naming an agent ("Banyu, …"), @mentioning its bot or replying to it → that agent
  • the coordinator answers every message that does NOT name an agent that has its own bot
    (so nothing is left unanswered, and agents without a bot are covered by the coordinator)
Private chats with any bot are always answered.

    python3 lib/group_rules.py [team.yaml]       # then: hermes gateway restart

Safe to re-run: the block is marked and replaced, never duplicated. Re-run whenever an agent gets or loses a bot.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from teamconf import load_team, profile_name  # noqa: E402

GREET = (r"(hi|hey|hello|hallo|halo|hai|morning|good\s+\w+|evening|afternoon|thanks|thank\s+you|thx|cheers|"
         r"pagi|siang|sore|malam|selamat\s+\w+|met\s+\w+|assalamu\w*|permisi|terima\s*kasih|makasih)")
EVERYONE = (r"(all|everyone|everybody|team|guys|folks|y'?all|agents|"
            r"semua(nya)?|kalian|teman[- ]?teman|kawan[- ]?kawan|rekan[- ]?rekan|tim|para\s+agent)")
GREETING_ALL = [
    rf"(?i)^\W*{GREET}\b[^?\n]{{0,40}}\b{EVERYONE}\b",
    rf"(?i)^\W*{EVERYONE}\W+{GREET}\b",
]
START, END = "# >>> hermes-multiagent group rules (lib/group_rules.py)", "# <<< hermes-multiagent group rules"


def names(member: dict) -> list[str]:
    return sorted({re.escape(member["name"].lower()), re.escape(member["id"].lower())})


def patterns(team: dict, member_id: str, agents_with_bot: list[str]) -> list[str]:
    if member_id == team["coordinator"]["id"]:
        others = [n for a in team["agents"] if a["id"] in agents_with_bot for n in names(a)]
        catch_all = [r"(?is)^(?!.*\b(" + "|".join(others) + r")\b)."] if others else [r"(?s)."]
        return catch_all + [r"(?i)\b(" + "|".join(names(team["coordinator"])) + r")\b"] + GREETING_ALL
    member = next(a for a in team["agents"] if a["id"] == member_id)
    return [r"(?i)\b(" + "|".join(names(member)) + r")\b"] + GREETING_ALL


def block(pats: list[str]) -> str:
    body = "\n".join("    - '" + p.replace("'", "''") + "'" for p in pats)   # YAML single-quoted: ' → ''
    return (f"{START}\ntelegram:\n  require_mention: true        # in groups, answer only when addressed (see patterns)\n"
            f"  exclusive_bot_mentions: true  # '@botX …' is handled by botX only\n  mention_patterns:\n{body}\n{END}\n")


def apply(text: str, new_block: str) -> tuple[str, str]:
    marked = re.compile(rf"(?ms)^{re.escape(START)}.*?^{re.escape(END)}\n?")
    if marked.search(text):
        return marked.sub(lambda _m: new_block, text, count=1), "updated"
    if re.search(r"(?m)^telegram:", text):
        return text, "SKIP"
    return text.rstrip("\n") + "\n\n" + new_block, "added"


def has_token(profile_dir: Path) -> bool:
    try:
        return any(re.match(r"\s*(export\s+)?TELEGRAM_BOT_TOKEN\s*=\s*\S", line)
                   for line in (profile_dir / ".env").read_text(encoding="utf-8").splitlines())
    except OSError:
        return False


def main(conf: str = "team.yaml", profiles: Path | None = None) -> int:
    team = load_team(conf)
    profiles = profiles or Path.home() / ".hermes" / "profiles"
    with_bot = [a["id"] for a in team["agents"] if has_token(profiles / profile_name(team, a["id"]))]
    without = [a["name"] for a in team["agents"] if a["id"] not in with_bot]
    if without:
        print(f"• No bot yet for {', '.join(without)}: messages naming them go to {team['coordinator']['name']}.")
    bad = 0
    for m in [team["coordinator"]] + team["agents"]:
        cfg = profiles / profile_name(team, m["id"]) / "config.yaml"
        if not cfg.exists():
            print(f"- {profile_name(team, m['id'])}: not installed, skipped")
            continue
        new, how = apply(cfg.read_text(encoding="utf-8"), block(patterns(team, m["id"], with_bot)))
        if how == "SKIP":
            bad += 1
            print(f"! {cfg}: already has a hand-written 'telegram:' section — replace it with:\n{block(patterns(team, m['id'], with_bot))}")
            continue
        cfg.write_text(new, encoding="utf-8")
        print(f"✓ {profile_name(team, m['id'])}: group rules {how}")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(*(sys.argv[1:2] or ["team.yaml"])) else 0)
