# 03 · Models

Every member has its own model, chosen with `hermes -p <profile> model` (step 5 of `./setup.sh` runs it for each member).
The model is deliberately **not** written into the generated `config.yaml`, so `./setup.sh --only install` never overwrites your choice.

## Option 1 · Claude subscription (Pro / Max), no API key

Hermes has an official plugin that uses your Claude subscription through the Claude Agent SDK.

`./setup.sh` does this for you; by hand:

```bash
npm install -g @anthropic-ai/claude-code      # the `claude` CLI, if missing
claude auth login                             # once per server (opens a login link)

hermes -p ops-aang plugins install NousResearch/hermes-official-plugins#claude-subscription-directsdk
hermes -p ops-aang model                      # choose "Claude Subscription DirectSDK", then a model
```

Repeat the plugin install and `model` for every profile that should use Claude — plugins are per profile.

Notes:
- Usage counts against your subscription's normal limits, shared with claude.ai and Claude Code.
- A team question is ~4–6 model calls, a meeting ~6–10, and cron alerts add more. A strong model for the coordinator and a
  faster one (e.g. Sonnet) for agents keeps you under the limits.
- The plugin is marked experimental by Nous Research; check its page in the Hermes plugin marketplace for current requirements.

## Option 2 · Any provider Hermes supports

OpenRouter, Google AI Studio (Gemini), Nous Portal, OpenAI, Anthropic API, local endpoints, …

```bash
hermes -p ops-banyu model      # pick provider, paste API key, pick model
```

Mixing is fine: e.g. Claude for the coordinator, Gemini Flash for agents.

## Fallbacks

If a provider is overloaded (HTTP 503) Hermes can fall back to another model; see `hermes -p <profile> fallback --help`.

## Changing a model later

```bash
hermes -p ops-geni model
hermes gateway restart
```
