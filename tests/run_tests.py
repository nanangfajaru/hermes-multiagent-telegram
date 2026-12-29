#!/usr/bin/env python3
"""Offline end-to-end tests: fake `hermes` binary + mock Telegram API. No network, no real bots.

    python3 tests/run_tests.py
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import yaml

ROOT = Path(__file__).resolve().parents[1]
FAILS = 0


def ok(cond: bool, msg: str) -> None:
    global FAILS
    print(("PASS " if cond else "FAIL ") + msg)
    FAILS += not cond


# ---------------------------------------------------------------- mock Telegram
SENT: list[dict] = []


class TG(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _reply(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self.do_POST()

    def do_POST(self):
        u = urlparse(self.path)
        m = re.match(r"/bot([^/]+)/(\w+)", u.path)
        token, method = m.group(1), m.group(2)
        n = int(self.headers.get("Content-Length") or 0)
        params = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode() if n else u.query).items()}
        if not token.startswith("TOK"):
            return self._reply({"ok": False, "error_code": 401, "description": "Unauthorized"})
        if method == "getMe":
            return self._reply({"ok": True, "result": {"username": token[3:].lower() + "_bot"}})
        if method == "getUpdates":
            return self._reply({"ok": True, "result": [{"message": {"chat": {"id": -100777, "type": "supergroup", "title": "Ops Room"}, "from": {"id": 111, "is_bot": False}}}]})
        if method == "sendMessage":
            SENT.append({"bot": token, **params})
            return self._reply({"ok": True, "result": {}})
        self._reply({"ok": False})


srv = HTTPServer(("127.0.0.1", 0), TG)
threading.Thread(target=srv.serve_forever, daemon=True).start()
TG_BASE = f"http://127.0.0.1:{srv.server_port}"

# ---------------------------------------------------------------- fake hermes
TMP = Path(tempfile.mkdtemp())
PROFILES = TMP / ".hermes" / "profiles"
PROFILES.mkdir(parents=True)
CALLS = TMP / "calls.jsonl"
FAKE = TMP / "hermes"
FAKE.write_text(f"""#!{sys.executable}
import json, os, shutil, sys
from pathlib import Path
a = sys.argv[1:]
open({str(CALLS)!r}, "a").write(json.dumps(a) + "\\n")
P = Path({str(PROFILES)!r})
if a[:2] == ["profile", "install"]:
    src = Path(a[2]); name = [l.split(": ", 1)[1] for l in (src / "distribution.yaml").read_text().splitlines() if l.startswith("name: ")][0]
    dst = P / name; keep = {{}}
    for f in (".env", "config.yaml"):
        if (dst / f).exists(): keep[f] = (dst / f).read_text()
    if dst.exists(): shutil.rmtree(dst)
    shutil.copytree(src, dst)
    for f, t in keep.items(): (dst / f).write_text(t)
elif len(a) >= 4 and a[0] == "-p" and a[2] == "-z":
    print(f"reply from {{a[1]}}")
""")
FAKE.chmod(0o755)
ENV = {**os.environ, "HERMES_BIN": str(FAKE), "TELEGRAM_API_BASE": TG_BASE, "HERMES_PROFILES_DIR": str(PROFILES),
       "HOME": str(TMP), "PATH": f"{TMP}:{os.environ['PATH']}", "TEAMWORK_SYNC": "1", "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
    ENV.pop(k, None)

# ---------------------------------------------------------------- 1. full wizard run (stdin answers)
conf = TMP / "team.yaml"
answers = "\n".join([
    "Ops Team", "ops", "We watch the city.", "English",            # team
    "Aang", "Coordinator", "🧭",                                    # coordinator
    "3",
    "Banyu", "Flood Agent", "🌊", "rivers and rain", "flood,river,rain",
    "Geni", "Fire Agent", "🔥", "fire hotspots", "fire,smoke",
    "Lindu", "Quake Agent", "🌐", "earthquakes", "quake",
    "TOKAANG", "TOKBANYU", "TOKBANYU", "BAD", "TOKGENI", "",          # tokens: dup + invalid rejected, Lindu without bot
    "", "1", "111,222",                                             # Enter after /hello, pick group 1, users (default = sender 111)
    "3",                                                            # models: skip
    "y",                                                            # hello message
]) + "\n"
o = subprocess.run([sys.executable, str(ROOT / "lib" / "wizard.py"), "--config", str(conf)], input=answers,
                   capture_output=True, text=True, env=ENV, timeout=120, cwd=ROOT)
out = o.stdout + o.stderr
ok(o.returncode == 0, f"wizard finished (exit {o.returncode})" + ("" if o.returncode == 0 else "\n" + out[-1500:]))
ok("That is Banyu's token" in out and "Telegram rejected" in out, "duplicate and invalid tokens are refused")
ok("Detected your user ID from the /hello message" in out and "111" in out, "user ID detected from the /hello sender")
ok("TOK" not in re.sub(r"\$ [^\n]*", "", out).replace("TOKEN", ""), "no token is ever printed")
names = sorted(p.name for p in PROFILES.iterdir())
ok(names == ["ops-aang", "ops-banyu", "ops-geni", "ops-lindu"], f"profiles installed: {names}")
env_b = (PROFILES / "ops-banyu" / ".env").read_text()
ok("TELEGRAM_BOT_TOKEN=TOKBANYU" in env_b and "TELEGRAM_HOME_CHANNEL=-100777" in env_b and "TELEGRAM_ALLOWED_USERS=111,222" in env_b,
   "agent .env has its own token, group and users")
ok("TELEGRAM_BOT_TOKEN" not in (PROFILES / "ops-lindu" / ".env").read_text(), "agent without bot has no token line")
ok(oct((PROFILES / "ops-aang" / ".env").stat().st_mode)[-3:] == "600", ".env is chmod 600")
ok("TOK" not in conf.read_text() and "-100777" in conf.read_text(), "team.yaml has the group id and no secrets")
ok((PROFILES / "ops-aang" / "role.txt").read_text().strip() == "coordinator" and (PROFILES / "ops-geni" / "role.txt").read_text().strip() == "geni",
   "role.txt per profile")
soul = (PROFILES / "ops-banyu" / "SOUL.md").read_text()
ok("Banyu" in soul and "Flood Agent" in soul and "Aang" in soul and "{{" not in soul, "agent SOUL rendered with roster, no placeholders left")
ok(any(s["text"].startswith("🧭 Coordinator (Aang):") and s["bot"] == "TOKAANG" for s in SENT), "hello message sent by the coordinator bot")
calls = [json.loads(x) for x in CALLS.read_text().splitlines()]
ok(["gateway", "restart"] in calls and ["-p", "ops-geni", "plugins", "enable", "teamwork"] in calls, "plugins enabled and gateway restarted")

# ---------------------------------------------------------------- 2. group rules
sys.path.insert(0, str(ROOT / "lib"))
import yaml  # noqa: E402


def who(text: str) -> list[str]:
    res = []
    for p in sorted(PROFILES.iterdir()):
        pats = yaml.safe_load((p / "config.yaml").read_text())["telegram"]["mention_patterns"]
        if any(re.search(x, text) for x in pats):
            res.append(p.name.split("-", 1)[1])
    return res


ok(who("hi all") == ["aang", "banyu", "geni", "lindu"], f"'hi all' → everyone {who('hi all')}")
ok(who("how is it today?") == ["aang"], "unaddressed question → coordinator only")
ok(who("Banyu, river ok?") == ["banyu"], "'Banyu, …' → Banyu only")
ok(who("Lindu, any quake?") == ["aang", "lindu"], "agent without bot → coordinator covers it")
ok(who("selamat pagi semua") == ["aang", "banyu", "geni", "lindu"], "Indonesian greeting to all works too")

# ---------------------------------------------------------------- 3. meeting & ask through the plugin
def plugin(code: str) -> str:
    c = f"import sys, json; sys.path.insert(0, {str(PROFILES / 'ops-aang' / 'plugins')!r}); import teamwork\n" + code
    out = subprocess.run([sys.executable, "-c", c], capture_output=True, text=True, env=ENV, timeout=120).stdout.strip()
    return out.splitlines()[-1] if out else ""


SENT.clear(); CALLS.write_text("")
r = json.loads(plugin("print(json.dumps(teamwork._on_pre_llm_call('s', 'Aang, let\\'s have a meeting about the river level')))"))
bots = [s["bot"] for s in SENT]
ok(r["action"] == "block" and r["message"].startswith("🧭 Coordinator (Aang):\nAlright team — let's go over river level."),
   f"meeting request → natural opener: {r['message'][:80]!r}")
ok(bots == ["TOKBANYU", "TOKAANG"], f"keyword 'river' → only Banyu reports, Aang closes: {bots}")
ok(all(not re.search(r"(started|will appear)", s["text"], re.I) for s in SENT), "no process narration in posted messages")

SENT.clear()
plugin("print(teamwork._on_pre_llm_call('s', 'Aang, meeting please'))")
bots = [s["bot"] for s in SENT]
ok(bots == ["TOKBANYU", "TOKGENI", "TOKAANG", "TOKBANYU", "TOKAANG"], f"general meeting → all agents, Lindu voiced by Aang: {bots}")
ok(SENT[2]["text"].startswith("🌐 Quake Agent (Lindu):"), "fallback message keeps Lindu's label")

SENT.clear()
r = json.loads(plugin("print(teamwork.team_ask({'question': 'any smoke near the river?'}))"))
bots = [s["bot"] for s in SENT]
ok(r["ok"] and bots == ["TOKBANYU", "TOKGENI", "TOKBANYU", "TOKAANG"], f"team_ask → Banyu, Geni (builds on Banyu), Banyu reacts, Aang sums up: {bots}")
ok(plugin("print(teamwork._on_pre_llm_call('s', 'what did the meeting decide?'))") == "None", "a question about a meeting does not start one")

reg = plugin("""
class C:
    def __init__(s): s.t, s.c, s.h = [], [], []
    def register_tool(s, **k): s.t.append(k['name'])
    def register_command(s, n, **k): s.c.append(n)
    def register_hook(s, n, f): s.h.append(n)
c = C(); teamwork.register(c); print(json.dumps([c.t, c.c, c.h]))""")
ok(json.loads(reg) == [["team_ask", "team_meeting"], ["team", "meeting"], ["pre_llm_call"]], f"coordinator registers tools/commands/hook: {reg}")
reg_a = subprocess.run([sys.executable, "-c", f"""import sys, json; sys.path.insert(0, {str(PROFILES / 'ops-geni' / 'plugins')!r}); import teamwork
class C:
    def __init__(s): s.t, s.c = [], []
    def register_tool(s, **k): s.t.append(k['name'])
    def register_command(s, n, **k): s.c.append(n)
    def register_hook(s, *a): pass
c = C(); teamwork.register(c); print(json.dumps([c.t, c.c]))"""], capture_output=True, text=True).stdout.strip()
ok(json.loads(reg_a) == [[], ["team"]], f"agents only get /team: {reg_a}")

# ---------------------------------------------------------------- 4. extension slot
custom = ROOT / "custom" / "banyu"
shutil.copytree(ROOT / "custom" / "_example", custom)
try:
    t = yaml.safe_load(conf.read_text())
    t["agents"][0]["plugins"] = ["example_api"]
    conf.write_text(yaml.safe_dump(t, sort_keys=False, allow_unicode=True))
    o = subprocess.run([sys.executable, str(ROOT / "lib" / "wizard.py"), "--config", str(conf), "--only", "install"],
                       capture_output=True, text=True, env=ENV, timeout=60, cwd=ROOT)
    pb = PROFILES / "ops-banyu"
    ok(o.returncode == 0 and (pb / "plugins" / "example_api" / "__init__.py").exists() and (pb / "cron" / "jobs.json").exists()
       and "## Data" in (pb / "SOUL.md").read_text(), "custom/<id>/ plugin, cron and SOUL.extra are installed")
    ok("TELEGRAM_BOT_TOKEN=TOKBANYU" in (pb / ".env").read_text(), "re-install keeps the bot token")
    ok("plugins/example_api" in (pb / "distribution.yaml").read_text(), "custom plugin is distribution-owned (updates propagate)")
finally:
    shutil.rmtree(custom, ignore_errors=True)
    shutil.rmtree(ROOT / "build", ignore_errors=True)

# ---------------------------------------------------------------- add_agent.py: one member per run
conf2 = TMP / "crew.yaml"
def add(answers: list[str]):
    o = subprocess.run([sys.executable, str(ROOT / "add_agent.py"), "--config", str(conf2)], input="\n".join(answers) + "\n",
                       capture_output=True, text=True, env=ENV, timeout=120, cwd=ROOT)
    return o, o.stdout + o.stderr
n0 = len(SENT)
o1, out1 = add(["Crew", "crew", "We watch the city.", "Indonesian",          # new team
                "Aang", "Koordinator", "",                                 # coordinator
                "TOKCAANG",                                                # bot
                "", "1", "",                                               # /hello, group 1, users (detected)
                "3"])                                                      # model later
ok(o1.returncode == 0 and (PROFILES / "crew-aang").exists(), "add_agent run 1 creates the coordinator profile" + ("" if o1.returncode == 0 else "\n" + out1[-1200:]))
env_a = (PROFILES / "crew-aang" / ".env").read_text()
ok("TELEGRAM_BOT_TOKEN=TOKCAANG" in env_a and "TELEGRAM_HOME_CHANNEL=-100777" in env_a and "TELEGRAM_ALLOWED_USERS=111" in env_a,
   "coordinator .env: own token, detected group and user")
o2, out2 = add(["Banyu", "Agent Banjir", "🌊", "rivers and rain", "banjir,sungai", "TOKCAANG", "TOKCBANYU", "3"])
ok(o2.returncode == 0 and "That is Aang's token" in out2, "run 2 adds Banyu and refuses the coordinator's token")
env_b = (PROFILES / "crew-banyu" / ".env").read_text()
ok("TELEGRAM_BOT_TOKEN=TOKCBANYU" in env_b and "TELEGRAM_HOME_CHANNEL=-100777" in env_b, "Banyu .env reuses the group without asking again")
o3, out3 = add(["Geni", "Agent Api", "🔥", "fire", "api,asap", "", "3"])
ok(o3.returncode == 0 and "TELEGRAM_BOT_TOKEN" not in (PROFILES / "crew-geni" / ".env").read_text(), "run 3 adds Geni without a bot")
t2 = yaml.safe_load(conf2.read_text())
ok([x["name"] for x in t2["agents"]] == ["Banyu", "Geni"] and t2["coordinator"]["name"] == "Aang", "team.yaml grows one member per run")
soul = (PROFILES / "crew-aang" / "SOUL.md").read_text()
ok("Banyu" in soul and "Geni" in soul, "coordinator refreshed: its SOUL knows the new agents")
ok("mention_patterns" in (PROFILES / "crew-banyu" / "config.yaml").read_text(), "group rules written for the new agent")
hello = [m for m in SENT[n0:] if m["bot"] == "TOKCBANYU"]
ok(bool(hello) and "Banyu" in hello[0]["text"], "new agent says hello in the group from its own bot")
o4, out4 = add(["Banyu", "y", "Agent Banjir", "🌊", "rivers", "banjir", "y", "3"])
t4 = yaml.safe_load(conf2.read_text())
ok(o4.returncode == 0 and len(t4["agents"]) == 2 and "TOKCBANYU" in (PROFILES / "crew-banyu" / ".env").read_text(),
   "re-running with an existing name updates it (keeps the bot) instead of duplicating")
ok("TOK" not in re.sub(r"\$ [^\n]*", "", out1 + out2 + out3 + out4).replace("TOKEN", ""), "add_agent never prints a token")

print(f"\n{'ALL PASSED' if not FAILS else f'{FAILS} FAILED'}")
sys.exit(1 if FAILS else 0)
