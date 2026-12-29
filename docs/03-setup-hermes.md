# Step 3 · Setup Hermes

Add the team one member per command.

```bash
git clone https://github.com/nanangfajaru/hermes-multiagent-telegram.git
cd hermes-multiagent-telegram
python3 add_agent.py      # run 1: the coordinator
python3 add_agent.py      # run 2, 3, …: one agent each (up to 5)
```

## What one run asks

| | You answer | Done for you |
|---|---|---|
| **Team** (first run only) | team name, short id, one-sentence description, language | saved to `team.yaml` |
| **Member** | name, title, emoji; for agents also focus and keywords | added to `team.yaml` |
| **Bot** | paste its token from step 2 (hidden) | checked with Telegram; another member's token is refused |
| **Group** (first run only) | send `/hello@<coordinator_bot>` in the group | group ID and your user ID detected |
| **Model** | Claude subscription, another provider, or later | the Hermes model picker opens for this member |

Then, automatically: the profile is created (`.env` with `chmod 600`), the other members are refreshed so they know the
newcomer, group rules are updated, the gateway restarts, and the new bot says hello in the group.

- Run it again with an **existing name** to update that member (new token, new model, new focus).
- An agent may be added **without a bot** (press Enter at the token); the coordinator speaks for it until you re-run with a token.
- `python3 add_agent.py --list` shows every member, its profile and whether it has a bot.

**Done when:** you write `hi all` in the group and every bot answers.

### All at once instead

`./setup.sh` asks the same questions for the whole team in one guided pass (2–5 agents).
Re-run one part any time: `./setup.sh --only <team|bots|ids|install|models|rules|gateway|check>`.

## Choosing models

### Claude subscription (Pro / Max), no API key

The wizard installs the official plugin and logs in for you. By hand, per profile:

```bash
npm install -g @anthropic-ai/claude-code      # the `claude` CLI, if missing
claude auth login                             # once per server

hermes -p ops-aang plugins install NousResearch/hermes-official-plugins#claude-subscription-directsdk
hermes -p ops-aang model                      # choose "Claude Subscription DirectSDK", then a model
```

- Usage counts against your subscription's limits, shared with claude.ai and Claude Code.
- A team question is ~4–6 model calls, a meeting ~6–10. A strong model for the coordinator and a faster one (e.g. Sonnet) for agents keeps you under the limits.
- The plugin is marked experimental by Nous Research; check its marketplace page for current requirements.

### Any other provider

OpenRouter, Google AI Studio (Gemini), Nous Portal, OpenAI, Anthropic API, local endpoints, … Mixing is fine.

```bash
hermes -p ops-banyu model      # pick provider, paste API key, pick model
```

The model is deliberately **not** written into the generated config, so updates never overwrite your choice.
If a provider is overloaded, see `hermes -p <profile> fallback --help`.

## Later

```bash
hermes -p ops-geni model && hermes gateway restart     # change a model
cd hermes-multiagent-telegram && git pull               # update the team
./setup.sh --only install && hermes gateway restart     #   keeps models, tokens and memory
```

Next: [How the team works](04-how-it-works.md) · [Extending your agents](05-extending.md) · [Troubleshooting](06-troubleshooting.md)
