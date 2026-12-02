# Extending your agents

Everything in `custom/<member-id>/` is copied into that member's Hermes profile by `./setup.sh --only install`
(or `python3 lib/build.py`). Nothing here is required — a team works without it.

```
custom/<id>/
  SOUL.extra.md        appended to the agent's personality (rules, thresholds, tone, domain facts)
  plugins/<name>/      Hermes plugins = tools the agent can call (your APIs, databases, sensors)
  skills/<name>/       Hermes skills (step-by-step procedures the agent loads on demand)
  scripts/*            helper scripts, e.g. cron gates
  cron.json            scheduled jobs; they post to the group (start paused)
  config.extra.yaml    extra Hermes config, applied on FIRST install only
```

`_example/` shows all of it: a tool plugin that reads your JSON API, a SOUL addition, and a cron job whose gate
script wakes the agent only when a level changes. To use it for agent `banyu`:

```bash
cp -r custom/_example custom/banyu
mv custom/banyu/plugins/example_api custom/banyu/plugins/river_api   # rename the folder…
# …and `name:` in plugin.yaml, the tool name, and the toolset (keep them unique per plugin)
```

Then in `team.yaml` add the plugin to that agent and re-install:

```yaml
agents:
  - id: banyu
    plugins: [river_api]
```

```bash
echo "EXAMPLE_API_BASE=https://your.api" >> ~/.hermes/profiles/<slug>-banyu/.env
./setup.sh --only install
hermes -p <slug>-banyu cron list                 # jobs start paused
hermes -p <slug>-banyu cron resume example-watch
hermes gateway restart
```

See `docs/05-extending.md` for the plugin API, meeting prompts and other extension points.
