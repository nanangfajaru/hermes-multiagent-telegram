# Step 3 · Setup Hermes

One command builds and starts the whole team.

```bash
git clone https://github.com/nanangfajaru/hermes-multiagent-telegram.git
cd hermes-multiagent-telegram
./setup.sh
```

## What it asks you

| | You answer | Done for you |
|---|---|---|
| **Team** | team name, language, coordinator, 2–5 agents (name, title, emoji, focus) | saved to `team.yaml` |
| **Bots** | paste each token from step 2 (hidden) | each token checked with Telegram; duplicates refused |
| **IDs** | send `/hello@<coordinator_bot>` in the group when asked | your user ID and the group ID detected |
| **Models** | pick a model per member (see below) | — |

Everything else is automatic: one Hermes profile per member (`.env` with `chmod 600`), group rules (who answers what),
one host gateway for all bots, and a final check that posts a hello to the group.

**Done when:** you write `hi all` in the group and every bot answers.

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
