#!/usr/bin/env python3
"""Interactive setup for a coordinator + 2–5 agent team on Hermes Agent and Telegram.

Run through ./setup.sh. Every step is safe to re-run.

    ./setup.sh                     full setup
    ./setup.sh --only bots         just one step: team | bots | ids | install | models | rules | gateway | check
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import build as builder  # noqa: E402
import doctor  # noqa: E402
import group_rules  # noqa: E402
from teamconf import MAX_AGENTS, MIN_AGENTS, TeamError, load_team, members, profile_name, save_team, validate  # noqa: E402

HERMES = os.environ.get("HERMES_BIN", "hermes")
TG = os.environ.get("TELEGRAM_API_BASE", "https://api.telegram.org").rstrip("/")
PROFILES = Path(os.environ.get("HERMES_PROFILES_DIR", Path.home() / ".hermes" / "profiles"))
CLAUDE_PLUGIN = "NousResearch/hermes-official-plugins#claude-subscription-directsdk"
HERMES_INSTALL = "curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash"
STEPS = ["team", "bots", "ids", "install", "models", "rules", "gateway", "check"]

B, D, G, Y, R, X = "\033[1m", "\033[2m", "\033[32m", "\033[33m", "\033[31m", "\033[0m"
if not sys.stdout.isatty():
    B = D = G = Y = R = X = ""


# ------------------------------------------------------------------ small helpers
def title(n: int, text: str) -> None:
    print(f"\n{B}━━ Step {n}/8 · {text} ━━{X}")


def ask(q: str, default: str = "") -> str:
    a = input(f"{q}{f' [{default}]' if default else ''}: ").strip()
    return a or default


def ask_int(q: str, lo: int, hi: int, default: int) -> int:
    while True:
        a = ask(f"{q} ({lo}–{hi})", str(default))
        if a.isdigit() and lo <= int(a) <= hi:
            return int(a)
        print(f"{R}Please enter a number from {lo} to {hi}.{X}")


def yes(q: str, default: bool = True) -> bool:
    a = input(f"{q} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
    return default if not a else a.startswith("y")


def pause(msg: str = "Press Enter when done") -> None:
    input(f"{D}{msg}…{X}")


def run(args: list[str], interactive: bool = False) -> int:
    print(f"{D}$ {' '.join(args)}{X}")
    if interactive:
        return subprocess.call(args)
    o = subprocess.run(args, capture_output=True, text=True)
    if o.returncode:
        print((o.stdout + o.stderr).strip()[-800:])
    return o.returncode


def slugify(s: str, n: int = 16) -> str:
    s = re.sub(r"[^a-z0-9]+", "", s.lower())
    return (s if s[:1].isalpha() else "a" + s)[:n] or "agent"


def tg(token: str, method: str, **params) -> dict:
    url = f"{TG}/bot{token}/{method}"
    data = urllib.parse.urlencode(params).encode() if params else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=20) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except ValueError:
            return {"ok": False, "error_code": e.code, "description": str(e)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "description": str(e)}


def read_env(path: Path) -> dict:
    return doctor.read_env(path)


def write_env(path: Path, values: dict) -> None:
    """Set/replace keys in a .env file, keep everything else, chmod 600. Values are never printed."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    keys = set(values)
    kept = [ln for ln in lines if not re.match(rf"\s*(export\s+)?({'|'.join(map(re.escape, keys))})\s*=", ln)] if keys else lines
    for k, v in values.items():
        if v is not None and v != "":
            kept.append(f"{k}={v}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(kept).strip() + "\n", encoding="utf-8")
    os.chmod(path, 0o600)


# ------------------------------------------------------------------ steps
def step_preflight() -> None:
    if sys.version_info < (3, 9):
        sys.exit("Python 3.9+ is required.")
    if shutil.which(HERMES):
        return
    print(f"{Y}Hermes Agent is not installed (no `hermes` on PATH).{X}")
    if yes(f"Install it now with the official installer?\n  {HERMES_INSTALL}\n"):
        subprocess.call(["bash", "-c", HERMES_INSTALL])
        print(f"\n{B}Open a new shell (or `source ~/.bashrc`) so `hermes` is on PATH, then run ./setup.sh again.{X}")
    else:
        print("Install Hermes first (see docs/01-hermes.md), then run ./setup.sh again.")
    sys.exit(0)


def step_team(conf: Path) -> dict:
    title(1, "Your team")
    if conf.exists():
        try:
            team = load_team(conf)
            print(f"Found {conf}: {team['team']['name']} — {team['coordinator']['name']} + "
                  f"{', '.join(a['name'] for a in team['agents'])}")
            if yes("Use it?"):
                return team
        except TeamError as e:
            print(f"{R}{conf} is invalid: {e}{X}")
    print("A coordinator leads the team; each agent covers one area. Names are how you call them in the group "
          "(\"Banyu, how's the river?\"), so keep them short and distinct.\n")
    name = ask("Team name", "My Team")
    team = {"team": {"name": name, "slug": ask("Short id for profile names (lowercase)", slugify(name, 12)),
                     "description": ask("What does the team do? (one sentence, goes into every agent's personality)",
                                        "We monitor our area and keep the people in this group informed."),
                     "language": ask("Language the agents reply in", "English")}}
    print(f"\n{B}Coordinator{X}")
    cn = ask("Name", "Aang")
    team["coordinator"] = {"id": slugify(cn), "name": cn, "title": ask("Title", "Coordinator"), "emoji": ask("Emoji", "🧭")}
    n = ask_int("\nHow many specialist agents?", MIN_AGENTS, MAX_AGENTS, 3)
    team["agents"] = []
    for i in range(1, n + 1):
        print(f"\n{B}Agent {i}/{n}{X}")
        an = ask("Name (one word)", "")
        while not an or slugify(an) in [team["coordinator"]["id"]] + [a["id"] for a in team["agents"]]:
            an = ask(f"{R}Name required and must be unique{X} — name", "")
        team["agents"].append({
            "id": slugify(an), "name": an,
            "title": ask("Title", f"Agent {i}"),
            "emoji": ask("Emoji", "🤖"),
            "focus": ask("Focus (what this agent watches/knows)", ""),
            "keywords": [k.strip() for k in ask("Keywords that should pull this agent into a question (comma-separated)", "").split(",") if k.strip()],
        })
    team["telegram"] = {"allowed_users": [], "group_id": ""}
    team = validate(team)
    save_team(team, conf)
    print(f"{G}✓ Saved {conf} (edit it any time, then re-run ./setup.sh).{X}")
    return team


def step_bots(team: dict) -> dict:
    title(2, "Telegram bots (one per member)")
    print(f"""In Telegram, open {B}@BotFather{X} and for EACH member below:
  1. /newbot → display name (e.g. "{team['agents'][0]['title']} ({team['agents'][0]['name']})") → a username ending in "bot"
  2. copy the token (keep it secret — never paste it into a chat)
  3. /setprivacy → choose the bot → {B}Disable{X}   ← do this BEFORE adding the bot to the group
  4. add the bot to your team group
{D}Order matters: Telegram applies the privacy setting when a bot joins. If a bot joined before you disabled
privacy, remove it from the group and add it again.{X}
""")
    tokens, seen = {}, {}
    for m in members(team):
        is_coord = m["id"] == team["coordinator"]["id"]
        prof = PROFILES / profile_name(team, m["id"])
        old = read_env(prof / ".env").get("TELEGRAM_BOT_TOKEN")
        label = f"{m['emoji']} {m['name']} ({m['title']})"
        if old:
            u = (tg(old, "getMe").get("result") or {}).get("username")
            if u and old not in seen and yes(f"{label}: keep existing bot @{u}?"):
                tokens[m["id"]], seen[old] = old, m["name"]
                continue
        while True:
            hint = "" if is_coord else " (empty = no bot for now; the coordinator speaks for it)"
            t = getpass.getpass(f"{label} — paste bot token{hint} (hidden): ").strip()
            if not t:
                if is_coord:
                    print(f"{R}The coordinator needs a bot.{X}")
                    continue
                tokens[m["id"]] = None
                break
            if t in seen:
                print(f"{R}That is {seen[t]}'s token. Every member needs its own bot.{X}")
                continue
            r = tg(t, "getMe")
            if not r.get("ok"):
                print(f"{R}Telegram rejected this token ({r.get('description', 'invalid')}). Copy it again from @BotFather.{X}")
                continue
            print(f"{G}✓ @{r['result']['username']}{X}")
            tokens[m["id"]], seen[t] = t, m["name"]
            break
    return tokens


def step_ids(team: dict, conf: Path, coord_token: str) -> dict:
    """Group ID and allowed users from one /hello message in the group: the group comes from the chat,
    your user ID from the sender. Both can still be typed by hand."""
    title(3, "Your group and who may talk to the bots")
    tgc = team["telegram"]
    pengirim: list[str] = []
    if not (tgc.get("group_id") and yes(f"Use group {tgc['group_id']}?")):
        tgc["group_id"] = ""
        me = (tg(coord_token, "getMe").get("result") or {}).get("username", "your_coordinator_bot")
        while True:
            print(f"\nIn the team group, send: {B}/hello@{me}{X}")
            pause()
            r = tg(coord_token, "getUpdates", timeout="0")
            if r.get("error_code") == 409:
                print(f"{Y}The gateway is already polling this bot. Run `hermes gateway stop` in another shell, then try again.{X}")
                if not yes("Try again?"):
                    break
                continue
            chats, oleh = {}, {}
            for u in r.get("result", []):
                msg = u.get("message") or u.get("my_chat_member") or u.get("channel_post") or {}
                c = msg.get("chat") or {}
                if c.get("type") in ("group", "supergroup"):
                    chats[str(c["id"])] = c.get("title", "")
                    f = msg.get("from") or {}
                    if f.get("id") and not f.get("is_bot"):
                        oleh.setdefault(str(c["id"]), [])
                        if str(f["id"]) not in oleh[str(c["id"])]:
                            oleh[str(c["id"])].append(str(f["id"]))
            if not chats:
                print(f"{Y}No group message seen yet. Make sure the bot is in the group (added after privacy was disabled).{X}")
                if yes("Try again?"):
                    continue
                break
            items = list(chats.items())
            for i, (cid, t) in enumerate(items, 1):
                print(f"  {i}. {t}  ({cid})")
            pick = ask_int("Which group", 1, len(items), 1)
            tgc["group_id"] = items[pick - 1][0]
            pengirim = oleh.get(tgc["group_id"], [])
            break
        if not tgc.get("group_id"):
            tgc["group_id"] = ask("Group ID (starts with -100)", "")
    awal = ",".join(tgc.get("allowed_users") or pengirim)
    if pengirim and not tgc.get("allowed_users"):
        print(f"Detected your user ID from the /hello message: {B}{', '.join(pengirim)}{X}")
    else:
        print("Your numeric Telegram user ID: message @userinfobot (or @RawDataBot) and copy the number.")
    users = ask("Allowed user IDs (comma-separated; add teammates now or later)", awal)
    tgc["allowed_users"] = [u.strip() for u in users.split(",") if u.strip().lstrip("-").isdigit()]
    save_team(team, conf)
    print(f"{G}✓ Group {tgc['group_id']} · {len(tgc['allowed_users'])} allowed user(s){X}")
    return team


def step_install(team: dict, conf: Path, tokens: dict | None) -> None:
    title(4, "Create the Hermes profiles")
    out = ROOT / "build"
    builder.build(conf, out)
    for m in members(team):
        name = profile_name(team, m["id"])
        prof = PROFILES / name
        flag = "--force" if prof.exists() else "--alias"
        if run([HERMES, "profile", "install", str(out / name), flag]):
            sys.exit(f"{R}Installing {name} failed (see above).{X}")
        values = {"TELEGRAM_ALLOWED_USERS": ",".join(team["telegram"]["allowed_users"]),
                  "TELEGRAM_HOME_CHANNEL": team["telegram"]["group_id"]}
        if tokens is not None:
            values["TELEGRAM_BOT_TOKEN"] = tokens.get(m["id"]) or None   # None removes the key (no bot)
        write_env(prof / ".env", values)
        for p in ["teamwork"] + m.get("plugins", []):
            run([HERMES, "-p", name, "plugins", "enable", p])
        print(f"{G}✓ {name}{X}")


def step_models(team: dict) -> None:
    title(5, "Models")
    print(f"""Each member can use a different model. Options:
  1. Claude subscription (Pro/Max) via the official Hermes plugin — no API key; usage counts against your plan
  2. Another provider (OpenRouter, Google AI Studio/Gemini, Nous Portal, OpenAI, …) — chosen inside Hermes
  3. Skip for now (run `hermes -p <profile> model` later)
{D}Tip: a strong model for the coordinator, a faster/cheaper one for agents. A team question costs ~4–6 model calls.{X}""")
    choice = ask_int("Choice", 1, 3, 1)
    if choice == 3:
        return
    if choice == 1:
        if not shutil.which("claude"):
            print(f"{Y}The Claude Code CLI (`claude`) is required for the subscription plugin.{X}")
            if shutil.which("npm") and yes("Install it with `npm install -g @anthropic-ai/claude-code`?"):
                run(["npm", "install", "-g", "@anthropic-ai/claude-code"], interactive=True)
            else:
                print("Install Claude Code (https://docs.claude.com/en/docs/claude-code), then re-run: ./setup.sh --only models")
                return
        if yes("Log in to Claude now (`claude auth login`)? Skip if already logged in", False):
            run(["claude", "auth", "login"], interactive=True)
        for m in members(team):
            run([HERMES, "-p", profile_name(team, m["id"]), "plugins", "install", CLAUDE_PLUGIN])
        print(f'In each picker below choose {B}"Claude Subscription DirectSDK"{X}, then the model.')
    for m in members(team):
        name = profile_name(team, m["id"])
        print(f"\n{B}{m['emoji']} {m['name']} ({name}){X}")
        run([HERMES, "-p", name, "model"], interactive=True)


def step_rules(conf: Path) -> None:
    title(6, "Group behaviour")
    print("Greetings to everyone → all reply · a name → that agent · anything else → the coordinator asks the team.")
    group_rules.main(str(conf), PROFILES)


def step_gateway() -> None:
    title(7, "Start the bots")
    print("Hermes runs ONE host gateway that serves every profile (all bots).")
    st = subprocess.run([HERMES, "gateway", "status"], capture_output=True, text=True)
    if "not installed" in (st.stdout + st.stderr).lower() or st.returncode:
        run([HERMES, "gateway", "install"], interactive=True)
    if shutil.which("loginctl"):
        user = os.environ.get("USER") or getpass.getuser()
        if run(["loginctl", "enable-linger", user]):
            print(f"{Y}Could not enable linger. Run `sudo loginctl enable-linger {user}` so the bots survive logout.{X}")
    if run([HERMES, "gateway", "restart"]):
        run([HERMES, "gateway", "stop"])
        run([HERMES, "gateway", "start"])
    print(f"{G}✓ Gateway restarted{X} {D}(Telegram 'Connecting…/Connected' lines in the log are logged as WARNING — that is normal){X}")


def step_check(team: dict, conf: Path) -> None:
    title(8, "Check")
    problems = doctor.check(str(conf), PROFILES)
    coord = PROFILES / profile_name(team, team["coordinator"]["id"])
    env = read_env(coord / ".env")
    if env.get("TELEGRAM_BOT_TOKEN") and env.get("TELEGRAM_HOME_CHANNEL") and yes("Send a hello message to the group?"):
        c = team["coordinator"]
        names = ", ".join(a["name"] for a in team["agents"])
        msg = (f"{c['emoji']} {c['title']} ({c['name']}):\n{team['team']['name']} is online — {names} and me.\n"
               f"Say \"hi all\", ask me anything, call an agent by name, or ask for a meeting.")
        ok = tg(env["TELEGRAM_BOT_TOKEN"], "sendMessage", chat_id=env["TELEGRAM_HOME_CHANNEL"], text=msg).get("ok")
        print(f"{G}✓ sent{X}" if ok else f"{R}could not send (is the bot in the group?){X}")
    c, a0 = team["coordinator"], team["agents"][0]
    print(f"""
{B}Try it in the group{X}
  hi all                                   → everybody says hi
  how are things today?                    → {c['name']} asks the team, they answer from their own bots, {c['name']} sums up
  {a0['name']}, anything I should know?           → only {a0['name']} answers
  {c['name']}, let's have a meeting about today   → {c['name']} opens, agents report, {c['name']} closes

Re-run any step:  ./setup.sh --only <team|bots|ids|install|models|rules|gateway|check>
Health check:     python3 lib/doctor.py""")
    if problems:
        print(f"\n{Y}Fix first:{X}\n- " + "\n- ".join(problems))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(ROOT / "team.yaml"))
    ap.add_argument("--only", choices=STEPS)
    a = ap.parse_args()
    conf = Path(a.config)
    print(f"{B}Hermes multi-agent team for Telegram{X} — coordinator + {MIN_AGENTS}–{MAX_AGENTS} agents, one group, every agent its own bot.")
    step_preflight()
    try:
        if a.only and a.only != "team":
            team = load_team(conf)
        else:
            team = step_team(conf)
            if a.only:
                return
        if a.only in (None, "bots", "ids"):
            tokens = step_bots(team) if a.only in (None, "bots") else None
            coord_tok = (tokens or {}).get(team["coordinator"]["id"]) or read_env(
                PROFILES / profile_name(team, team["coordinator"]["id"]) / ".env").get("TELEGRAM_BOT_TOKEN")
            if a.only in (None, "ids"):
                if not coord_tok:
                    sys.exit("The coordinator's bot token is needed first: ./setup.sh --only bots")
                team = step_ids(team, conf, coord_tok)
            if a.only == "bots" or a.only is None:
                step_install(team, conf, tokens)
            elif a.only == "ids":
                step_install(team, conf, None)
            if a.only:
                return
        steps = {"install": lambda: step_install(team, conf, None), "models": lambda: step_models(team),
                 "rules": lambda: step_rules(conf), "gateway": step_gateway, "check": lambda: step_check(team, conf)}
        for s in (["models", "rules", "gateway", "check"] if a.only is None else [a.only]):
            steps[s]()
    except TeamError as e:
        sys.exit(f"{R}{e}{X}")
    except KeyboardInterrupt:
        sys.exit("\nStopped. Re-run ./setup.sh any time — finished steps are kept.")


if __name__ == "__main__":
    main()
