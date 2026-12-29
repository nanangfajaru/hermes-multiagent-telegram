# 06 · Troubleshooting

Start with the health check — it never prints tokens:

```bash
python3 lib/doctor.py
hermes gateway status
journalctl --user -u hermes-gateway -p err -n 50 --no-pager     # real errors only
```

| Symptom | Cause → fix |
|---|---|
| `Profile '<name>' does not get a gateway of its own` | Hermes runs one **host** gateway for all profiles. Use `hermes gateway install/start/restart` without `-p`. |
| Gateway error: *both configure telegram with the same credential* | Two profiles share a token. `python3 lib/doctor.py` shows which; give one its own bot: `./setup.sh --only bots`. |
| Many `WARNING … Connecting to Telegram / Connected (polling mode)` lines | Normal: Hermes logs connection info at WARNING level, once per bot. |
| `WARNING … profile '<old>' has no resolvable home` | Sessions of a deleted profile. `hermes profile purge-identity <old>` then `hermes gateway restart`. |
| A bot never reacts in the group | It joined before privacy was disabled. `/setprivacy` → Disable, remove it from the group, add it again. |
| Every bot answers every message | Group rules missing: `./setup.sh --only rules && hermes gateway restart`. |
| The coordinator answers for an agent that has a bot | That agent's `.env` has no token or its profile is missing — `python3 lib/doctor.py`. Details per turn: `plugin-data/teamwork/meeting.log` in the coordinator profile (`via_coordinator` explains why). |
| The coordinator writes the agents' answers itself | The model ignored the tools. Meetings started by chat are handled by the hook regardless; for questions, a stronger coordinator model follows the SOUL better. |
| "a meeting is already running" | One at a time. A crashed run's lock expires after 15 min, or delete `plugin-data/teamwork/meeting.lock`. |
| Group ID step shows *409 Conflict* | The gateway is polling the coordinator bot. `hermes gateway stop`, rerun `./setup.sh --only ids`, then `./setup.sh --only gateway`. |
| `Cron job … has no model configured` | That profile has no model yet: `hermes -p <profile> model`. |
| Claude: `Failed to load user provider plugin` | Hermes too old for the subscription plugin: `hermes update`. |
| Claude: logged-out errors | `claude auth login` on the server (as the same user that runs the gateway). |
| Provider 503 / "high demand" | Temporary overload. Retry, switch model, or add a fallback (`hermes -p <profile> fallback --help`). |
| Bots stop when you log out of SSH | `sudo loginctl enable-linger $USER` (`./setup.sh` does this when it starts the gateway). |
| A Hermes command in this repo no longer exists | Hermes changes quickly. Run the command with `--help`, adapt, and please open an issue. |

## Starting over for one member

```bash
hermes profile delete <slug>-<id>
./setup.sh --only install        # recreates it; then: --only bots (token) and --only models
```

## Never share

Bot tokens, `.env` files, OAuth/API keys, screenshots showing them. If one leaks: @BotFather → `/revoke` (bot token) or
revoke the key at the provider, then `./setup.sh --only bots` / `--only models`.
