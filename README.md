# Hermes Multi-Agent Team for Telegram

Run a **coordinator + 2–5 specialist AI agents** in one Telegram group, built on [Hermes Agent](https://hermes-agent.nousresearch.com) by Nous Research.
Every agent has **its own Telegram bot, its own model and its own tools**. The coordinator leads: it answers general
questions by asking the right agents, holds team meetings, and sums things up — and you watch the whole conversation in the group.

```
 You: how are things today?
 🧭 Coordinator (Aang): Banyu, Geni — how does it look right now?
 🌊 Flood Agent (Banyu): River at 62% of capacity, no rain expected until tonight.
 🔥 Fire Agent (Geni): Adding to Banyu — dry air, 2 small hotspots in the east, both under control.
 🌊 Flood Agent (Banyu): Geni, the eastern canals are low, so water trucks should come from the north side.
 🧭 Coordinator (Aang): All calm overall. Keep an eye on the eastern hotspots this afternoon; nothing needed on floods.
```

One guided script (`./setup.sh`) takes you from a fresh server to a running team: it creates the profiles, checks every bot token,
finds your group ID, sets up the models (including **Claude Pro/Max through the official subscription plugin**), configures who
answers what in the group, and starts everything.

## What you get

| | |
|---|---|
| **One bot per member** | Each agent talks from its own bot, with its own model, personality (SOUL) and tools. |
| **Natural group behaviour** | "hi all" → everyone says hi · "Banyu, …" → only Banyu · anything else → the coordinator asks the team and sums up. |
| **Meetings** | "Aang, let's have a meeting about today" (or `/meeting <topic>`) → the coordinator opens, each agent reports, one reacts, the coordinator closes with priorities. Works in English and Indonesian out of the box. |
| **Fallback** | An agent without a bot yet is voiced by the coordinator (clearly labelled), so conversations never break. |
| **Extendable** | Drop your own plugins (APIs, databases, sensors), skills, cron alerts and SOUL rules into `custom/<agent-id>/`. |
| **Safe by default** | Tokens are typed hidden, validated, never printed and never stored in the repo; duplicate tokens are refused. |

## Quick start · 3 steps

You need: a Linux server (or WSL2) you can SSH into, Telegram, and a model account (Claude Pro/Max, OpenRouter, Gemini, …).

**1 · Hermes** — install Hermes Agent on the server ([details](docs/01-hermes.md))

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash && source ~/.bashrc
```

**2 · Telegram** — one group, and one bot per member from @BotFather: `/newbot` → keep the token → `/setprivacy` **Disable** → *then* add it to the group ([details](docs/02-telegram.md))

**3 · Setup Hermes** — add the team **one member per command** ([details](docs/03-setup-hermes.md))

```bash
git clone https://github.com/nanangfajaru/hermes-multiagent-telegram.git
cd hermes-multiagent-telegram
python3 add_agent.py      # 1st run: team name + the coordinator (and /hello in the group)
python3 add_agent.py      # each next run: one agent — name, focus, its bot token, its model
```

Each run creates one Hermes profile, writes its bot token, lets you pick its model, refreshes the others so they know the
newcomer, updates the group rules and restarts the gateway. The new bot says hello in the group. `python3 add_agent.py --list` shows the team.

Prefer one guided pass for the whole team? `./setup.sh` does the same for everyone at once.

With `./setup.sh` you can re-run one part any time: `./setup.sh --only <team|bots|ids|install|models|rules|gateway|check>`.
Bahasa Indonesia: [Mulai cepat](docs/MULAI-CEPAT.md).

More guides: [04 · How the team works](docs/04-how-it-works.md) · [05 · Extending your agents](docs/05-extending.md) · [06 · Troubleshooting](docs/06-troubleshooting.md)

## Talking to the team

| You write in the group | Who answers |
|---|---|
| `hi all` · `morning team` · `halo semua` | everyone, one line each |
| `how are things today?` | the coordinator asks the relevant agents → they answer from their own bots → coordinator sums up |
| `Banyu, is the river OK?` | Banyu only |
| `Banyu and Geni, any risk tonight?` | Banyu and Geni |
| `Aang, let's have a meeting about the weekend` · `/meeting weekend` | full meeting |
| private chat with any bot | that bot |

`/team` in any chat shows the roster.

## Repository layout

```
add_agent.py             add or update ONE member per run (profile, bot, model)
setup.sh                 whole team in one guided pass (installs PyYAML if needed, runs lib/wizard.py)
team.example.yaml        example team (Indonesian-language environmental team)
template/                SOUL templates for coordinator and agents
lib/
  wizard.py              the guided setup
  build.py               team.yaml → one Hermes profile distribution per member (build/)
  plugin/teamwork/       Hermes plugin: team_ask / team_meeting tools, meeting hook, /team /meeting
  meeting.py             relays team conversations (each turn by the agent's own profile and bot)
  group_rules.py         writes who-answers-what rules into each profile's config
  doctor.py              health check (never prints tokens)
custom/                  your extensions per member (see custom/README.md; _example/ included)
tests/run_tests.py       offline end-to-end tests (fake hermes + mock Telegram)
```

## Requirements and notes

- Hermes Agent with **profile distributions** and the **multiplexed host gateway** (one gateway for all profiles). The design comes from a team running on Hermes v0.23.5 (Dec 2026); `setup.sh` itself is covered by offline tests. Hermes moves fast — if a command changed, see [Troubleshooting](docs/06-troubleshooting.md) and please open an issue.
- Python 3.9+ (the Hermes installer brings its own Python; `setup.sh` uses the system `python3` and installs PyYAML).
- Cost: a team question uses ~4–6 model calls, a meeting ~6–10. With a Claude subscription this counts against your plan's limits.
- The agents only know what their model knows plus the tools you give them. For real data, add a plugin in `custom/<id>/plugins/` — see [Extending](docs/05-extending.md).

## Development

```bash
python3 tests/run_tests.py      # offline: fake hermes binary + mock Telegram API
python3 lib/build.py team.yaml  # inspect generated profiles in build/
```

## License

MIT — see [LICENSE](LICENSE).
