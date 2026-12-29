#!/usr/bin/env python3
"""Add ONE team member at a time: one command = one Hermes profile, its Telegram bot and its model.

    python3 add_agent.py            first run: team name + the coordinator; next runs: one agent each
    python3 add_agent.py --list     show the team

Run it once for the coordinator, then once per agent (up to 5). Every run also refreshes the other members
so they know the newcomer, updates the group rules and restarts the gateway. Running it again with an
existing name updates that member (new token, new model) instead of adding a duplicate.
"""
from __future__ import annotations

import argparse
import getpass
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "lib"))


def _need_yaml() -> None:
    try:
        import yaml  # noqa: F401
    except ImportError:
        print("Installing PyYAML…")
        for cmd in ([sys.executable, "-m", "pip", "install", "--user", "--quiet", "pyyaml"],
                    [sys.executable, "-m", "pip", "install", "--user", "--quiet", "--break-system-packages", "pyyaml"]):
            if subprocess.call(cmd, stderr=subprocess.DEVNULL) == 0:
                break
        else:
            sys.exit("Could not install PyYAML. Run `pip install pyyaml` (or `sudo apt install python3-yaml`) and try again.")
        import site, importlib  # noqa: E401
        sys.path.insert(0, site.getusersitepackages())
        importlib.invalidate_caches()


_need_yaml()
import wizard as w  # noqa: E402
from teamconf import MAX_AGENTS, TeamError, load_team, members, profile_name, save_team, validate  # noqa: E402

B, D, G, Y, R, X = w.B, w.D, w.G, w.Y, w.R, w.X
STEP = [0]


def head(text: str) -> None:
    STEP[0] += 1
    print(f"\n{B}━━ {STEP[0]} · {text} ━━{X}")


w.title = lambda n, text: None   # the wizard's "Step n/8" headers don't apply here


def new_team(conf: Path) -> dict:
    head("New team")
    name = w.ask("Team name", "My Team")
    return {"team": {"name": name,
                     "slug": w.ask("Short id for profile names (lowercase)", w.slugify(name, 12)),
                     "description": w.ask("What does the team do? (one sentence)", f"{name} keeps this group informed."),
                     "language": w.ask("Language the agents reply in", "English")},
            "coordinator": {}, "agents": [], "telegram": {"allowed_users": [], "group_id": ""}}


def ask_member(team: dict, coordinator: bool) -> tuple[dict, bool]:
    """Returns (member, is_update)."""
    head("The coordinator" if coordinator else f"New agent ({len(team['agents']) + 1} of max {MAX_AGENTS})")
    if coordinator:
        print("The coordinator leads the group: answers general questions by asking the agents, runs meetings, sums up.")
    while True:
        name = w.ask("Name (one word)", "Aang" if coordinator else "").strip()
        if name:
            break
        print(f"{R}A name is required.{X}")
    mid = w.slugify(name)
    pool = [team["coordinator"]] if coordinator else team["agents"]
    old = next((m for m in pool if m.get("id") == mid), None)
    if old and not w.yes(f"{name} already exists. Update {name} (token, model, details)?"):
        sys.exit("Nothing changed.")
    old = old or {}
    m = {"id": mid, "name": name,
         "title": w.ask("Title", old.get("title") or ("Coordinator" if coordinator else "Agent")),
         "emoji": w.ask("Emoji", old.get("emoji") or ("🧭" if coordinator else "🤖")),
         "plugins": old.get("plugins", [])}
    if not coordinator:
        m["focus"] = w.ask("Focus (what this agent watches/knows)", old.get("focus", ""))
        kw = w.ask("Keywords that pull this agent into a question (comma-separated)", ",".join(old.get("keywords", [])))
        m["keywords"] = [k.strip() for k in kw.split(",") if k.strip()]
    return m, bool(old)


def ask_token(team: dict, m: dict, coordinator: bool) -> str | None:
    head(f"Telegram bot for {m['name']}")
    print(f"""In {B}@BotFather{X}:  /newbot → name e.g. "{m['title']} ({m['name']})" → username ending in "bot"
               /setprivacy → choose the bot → {B}Disable{X}   ← before adding it to the group
Then add the bot to your team group.""")
    others = {}
    for o in members(team):
        if o["id"] != m["id"]:
            t = w.read_env(w.PROFILES / profile_name(team, o["id"]) / ".env").get("TELEGRAM_BOT_TOKEN")
            if t:
                others[t] = o["name"]
    old = w.read_env(w.PROFILES / profile_name(team, m["id"]) / ".env").get("TELEGRAM_BOT_TOKEN")
    if old:
        u = (w.tg(old, "getMe").get("result") or {}).get("username")
        if u and w.yes(f"Keep the current bot @{u}?"):
            return old
    while True:
        hint = "" if coordinator else " (empty = no bot yet; the coordinator speaks for it)"
        t = getpass.getpass(f"Paste the bot token{hint} (hidden): ").strip()
        if not t:
            if coordinator:
                print(f"{R}The coordinator needs a bot.{X}")
                continue
            return None
        if t in others:
            print(f"{R}That is {others[t]}'s token. Every member needs its own bot.{X}")
            continue
        r = w.tg(t, "getMe")
        if not r.get("ok"):
            print(f"{R}Telegram rejected this token ({r.get('description', 'invalid')}). Copy it again from @BotFather.{X}")
            continue
        print(f"{G}✓ @{r['result']['username']}{X}")
        return t


def install(team: dict, conf: Path, m: dict, token: str | None) -> None:
    head("Create the Hermes profile")
    out = ROOT / "build"
    w.builder.build(conf, out)
    for o in members(team):
        name = profile_name(team, o["id"])
        prof = w.PROFILES / name
        if o["id"] != m["id"] and not prof.exists():
            continue                                    # a member whose profile was removed: leave it alone
        flag = "--force" if prof.exists() else "--alias"
        if w.run([w.HERMES, "profile", "install", str(out / name), flag]):
            sys.exit(f"{R}Installing {name} failed (see above).{X}")
        values = {"TELEGRAM_ALLOWED_USERS": ",".join(team["telegram"]["allowed_users"]),
                  "TELEGRAM_HOME_CHANNEL": team["telegram"]["group_id"]}
        if o["id"] == m["id"]:
            values["TELEGRAM_BOT_TOKEN"] = token          # None removes the key (no bot yet)
        w.write_env(prof / ".env", values)
        for p in ["teamwork"] + o.get("plugins", []):
            w.run([w.HERMES, "-p", name, "plugins", "enable", p])
        print(f"{G}✓ {name}{' (new)' if o['id'] == m['id'] else ' (refreshed)'}{X}")


def model(team: dict, m: dict) -> None:
    head(f"Model for {m['name']}")
    name = profile_name(team, m["id"])
    print("""  1. Claude subscription (Pro/Max) via the official Hermes plugin, no API key
  2. Another provider (OpenRouter, Gemini, OpenAI, …), chosen inside Hermes
  3. Later (run `hermes -p <profile> model` yourself)""")
    choice = w.ask_int("Choice", 1, 3, 1)
    if choice == 3:
        return
    if choice == 1:
        if not w.shutil.which("claude"):
            print(f"{Y}The Claude Code CLI (`claude`) is needed for the subscription plugin.{X}")
            if w.shutil.which("npm") and w.yes("Install it with `npm install -g @anthropic-ai/claude-code`?"):
                w.run(["npm", "install", "-g", "@anthropic-ai/claude-code"], interactive=True)
            else:
                print(f"Install Claude Code, then run: hermes -p {name} model")
                return
        if w.yes("Log in to Claude now (`claude auth login`)? Skip if this server is already logged in", False):
            w.run(["claude", "auth", "login"], interactive=True)
        w.run([w.HERMES, "-p", name, "plugins", "install", w.CLAUDE_PLUGIN])
        print(f'In the picker choose {B}"Claude Subscription DirectSDK"{X}, then the model.')
    w.run([w.HERMES, "-p", name, "model"], interactive=True)


def show(team: dict) -> None:
    print(f"{B}{team['team']['name']}{X}  ·  group {team['telegram'].get('group_id') or '(not set)'}")
    for o in members(team):
        prof = w.PROFILES / profile_name(team, o["id"])
        bot = "bot ✓" if w.read_env(prof / ".env").get("TELEGRAM_BOT_TOKEN") else "no bot"
        role = "coordinator" if o["id"] == team["coordinator"].get("id") else "agent"
        print(f"  {o['emoji']} {o['name']:<10} {o['title']:<22} {role:<12} {profile_name(team, o['id']):<20} {bot}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(ROOT / "team.yaml"))
    ap.add_argument("--list", action="store_true", help="show the team and exit")
    a = ap.parse_args()
    conf = Path(a.config)
    try:
        if a.list:
            show(load_team(conf))
            return
        w.step_preflight()
        team = load_team(conf) if conf.exists() else new_team(conf)
        coordinator = not team["coordinator"].get("name")
        if not coordinator and len(team["agents"]) >= MAX_AGENTS and not w.yes(
                f"The team already has {MAX_AGENTS} agents. Update one of them?"):
            return
        m, update = ask_member(team, coordinator)
        if coordinator:
            team["coordinator"] = m
        elif update:
            team["agents"] = [m if x["id"] == m["id"] else x for x in team["agents"]]
        else:
            if len(team["agents"]) >= MAX_AGENTS:
                sys.exit(f"{R}A team has at most {MAX_AGENTS} agents.{X}")
            team["agents"].append(m)
        validate(team)
        token = ask_token(team, m, coordinator)
        save_team(team, conf)
        if coordinator or not team["telegram"].get("group_id"):
            coord_tok = token if coordinator else w.read_env(
                w.PROFILES / profile_name(team, team["coordinator"]["id"]) / ".env").get("TELEGRAM_BOT_TOKEN")
            head("Your group")
            team = w.step_ids(team, conf, coord_tok)
        install(team, conf, m, token)
        model(team, m)
        head("Group rules and gateway")
        w.group_rules.main(str(conf), w.PROFILES)
        w.step_gateway()
        if token and team["telegram"].get("group_id"):
            hello = (f"{m['emoji']} {m['title']} ({m['name']}): online and ready."
                     if not update else f"{m['emoji']} {m['title']} ({m['name']}): updated and back online.")
            ok = w.tg(token, "sendMessage", chat_id=team["telegram"]["group_id"], text=hello).get("ok")
            print(f"{G}✓ {m['name']} said hello in the group{X}" if ok else f"{Y}Could not post in the group (is the bot in it?){X}")
        print(f"\n{G}{B}Done: {m['name']} is part of the team.{X}")
        show(team)
        left = MAX_AGENTS - len(team["agents"])
        if left > 0:
            print(f"\nAdd the next agent:  {B}python3 add_agent.py{X}   ({left} more possible)")
        print(f"Try it in the group:  {B}hi all{X}")
    except TeamError as e:
        sys.exit(f"{R}{e}{X}")
    except KeyboardInterrupt:
        sys.exit("\nStopped. Run python3 add_agent.py again; finished parts are kept.")


if __name__ == "__main__":
    main()
