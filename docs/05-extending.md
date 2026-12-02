# 05 · Extending your agents

The repo gives you a working team; what each agent *knows* is up to you. Everything below is optional and per member.

## Where things go

```
custom/<member-id>/
  SOUL.extra.md        personality additions: domain rules, thresholds, tone, facts
  plugins/<name>/      tools (your APIs, databases, sensors)
  skills/<name>/       Hermes skills (procedures loaded on demand)
  scripts/*            helper scripts, e.g. cron gates
  cron.json            scheduled jobs that post to the group
  config.extra.yaml    extra Hermes config (first install only)
```

Apply with `./setup.sh --only install` (then `hermes gateway restart`). A working example lives in `custom/_example/`.

## 1. Personality and rules — `SOUL.extra.md`

Plain Markdown appended to the generated SOUL. Good for: what "warning" means in your domain, which units to use, who to
escalate to, what never to say.

## 2. Tools — a Hermes plugin

```
custom/banyu/plugins/river_api/
  plugin.yaml
  __init__.py
```

```yaml
# plugin.yaml
name: river_api
version: 0.1.0
description: River gauge readings
provides_tools: [river_level]
```

```python
# __init__.py
import json, os, urllib.request

def river_level(args, **_):
    url = os.environ["RIVER_API"] + "/gauges/" + args.get("gauge", "main")
    return json.dumps(json.load(urllib.request.urlopen(url, timeout=20)))

def register(ctx):
    ctx.register_tool(name="river_level", toolset="river_api", handler=river_level,
        schema={"name": "river_level", "description": "Current river level for a gauge",
                "parameters": {"type": "object", "properties": {"gauge": {"type": "string"}}}})
```

Then enable it for that member in `team.yaml` and put the secret in the profile's `.env`:

```yaml
agents:
  - id: banyu
    plugins: [river_api]
```

```bash
echo "RIVER_API=https://example.org/api" >> ~/.hermes/profiles/<slug>-banyu/.env
./setup.sh --only install && hermes gateway restart
```

Tips: return JSON strings, keep outputs small (a few KB), catch errors and return `{"error": …}` instead of raising.
Plugins can also register hooks (`ctx.register_hook`) and slash commands (`ctx.register_command`) — see the Hermes docs.

## 3. Alerts — `cron.json` + a gate script

A job runs a script first; the script prints one JSON line. `{"wakeAgent": false}` costs nothing; `{"wakeAgent": true,
"context": "…"}` wakes the agent, which writes one message and Hermes delivers it to the group (home channel).

```json
{"jobs": [{"id": "rivwatch", "name": "river-watch", "schedule": "every 15m", "script": "watch_river.py",
           "enabled_toolsets": ["river_api"], "deliver": "telegram",
           "prompt": "A watcher detected a change (see context). Write ONE short alert: first line = what happened + level."}]}
```

Jobs may arrive paused after install — check and resume:

```bash
hermes -p <slug>-banyu cron list
hermes -p <slug>-banyu cron resume river-watch
hermes -p <slug>-banyu cron run river-watch     # try it now
```

Only wake the agent on *changes* (store the last level in `plugin-data/`), or every run becomes a model call.

## 4. Team conversations

- `team.yaml → meeting.opener` — the coordinator's opener, `{topic}` is replaced.
- `team.yaml → meeting.triggers` — regex list that starts a meeting from chat.
- `team.yaml → meeting.max_messages`, `meeting.enabled`.
- `agents[].keywords` — words that pull an agent into a question or meeting.
- Turn prompts and the flow live in `lib/meeting.py` (`main()`): change lengths, add a second discussion round, etc.
- Group routing (greeting words, everyone words) lives in `lib/group_rules.py` (`GREET`, `EVERYONE`).

## 5. Starting a conversation from your own code

Any script on the server can start one (e.g. from a cron gate when two hazards coincide):

```bash
python3 ~/.hermes/profiles/<slug>-<coordinator>/scripts/meeting.py --topic "storm and high tide tonight" --agents banyu,sinar
python3 ~/.hermes/profiles/<slug>-<coordinator>/scripts/meeting.py --mode ask --question "Is the north road safe?" --topic north-road
```

## 6. More than 5 agents?

The 2–5 limit keeps meetings readable and costs predictable. It is `MAX_AGENTS` in `lib/teamconf.py`; larger teams also
need a higher `meeting.max_messages`.
