# 04 · How the team works

```
             Telegram group
   ┌──────────────────────────────────────┐
   │ you · coordinator bot · agent bots   │
   └──────────────┬───────────────────────┘
                  │ long polling (all bots)
        ┌─────────▼──────────┐
        │ Hermes host gateway│  one process, serves every profile
        └─────────┬──────────┘
   ┌──────────────┼──────────────────────────┐
   ▼              ▼                          ▼
 <slug>-aang    <slug>-banyu   …          <slug>-geni        Hermes profiles
 coordinator    agent                      agent             (own SOUL, model, tools, memory, .env)
   │ teamwork plugin: team_ask · team_meeting · meeting hook · /meeting
   └─► scripts/meeting.py ──► hermes -p <slug>-banyu -z "…"  ──► posts with Banyu's bot
                          └─► hermes -p <slug>-geni  -z "…"  ──► posts with Geni's bot
```

## Who answers in the group

Each profile's `config.yaml` gets a `telegram:` block (written by `lib/group_rules.py`) with `require_mention: true` and
`mention_patterns`:

| Message | Matching profiles |
|---|---|
| greeting + everyone word (`hi all`, `morning team`, `halo semua`, `makasih teman-teman`) | all |
| contains an agent's name or id | that agent |
| does **not** contain the name of any agent that has a bot | coordinator |
| `@botname …` at the start | only that bot (`exclusive_bot_mentions`) |

Private chats are always answered. Re-run `./setup.sh --only rules` after an agent gets or loses a bot.

Known limitation: replying to an agent's message *without* its name also reaches the coordinator (patterns cannot see
who a reply is for). Mention the agent's name in the reply to avoid that.

## Asking the team (`team_ask`)

For questions about conditions, data, risks or advice, the coordinator's SOUL tells it to call `team_ask` instead of
answering alone. Its reply is one sentence that passes the question on ("Banyu, Geni — how does it look?"). Then
`meeting.py --mode ask`:

1. picks agents whose `keywords` (or name) appear in the question, otherwise everyone (max 3)
2. asks each agent's **own profile** (`hermes -p <profile> -z`) — later agents see earlier answers and may build on them
3. lets the first agent react to the others (if 2+)
4. asks the coordinator for a short summary
5. posts every turn with **that member's bot**

## Meetings (`team_meeting`, `/meeting`, or just asking)

"Let's have a meeting about X", "meeting please", "rapatkan X", "ajak tim diskusi X" … are recognised by a
`pre_llm_call` hook on the coordinator, so a meeting starts even if the model would rather answer itself. The coordinator's
reply **is** the opener (`meeting.opener` in `team.yaml`), then:

opener → each agent reports (up to 5, building on each other) → one reaction → closing with ≤3 priority actions.

`meeting.max_messages` (default 10) caps the length. Triggers can be replaced with your own regex list (`meeting.triggers`).
Only one meeting runs at a time (lock in `plugin-data/teamwork/meeting.lock`, auto-expires after 15 min).

## Agents without a bot

`meeting.py` uses an agent's profile only if it is installed **and** has `TELEGRAM_BOT_TOKEN`. Otherwise the coordinator
answers "AS <agent>" and posts with its own bot under the agent's label. `python3 lib/doctor.py` shows who is in which state.

## Cost

Every turn is one model call by that member's model: ask ≈ 4–6 calls, meeting ≈ 6–10.

## Files per profile

```
SOUL.md           personality (generated + custom/<id>/SOUL.extra.md)          owned by the distribution
role.txt          "coordinator" or the agent id                                 owned
team.json         roster and meeting settings (no secrets)                      owned
plugins/teamwork  the plugin                                                    owned
scripts/meeting.py                                                              owned
config.yaml       plugins, group rules, YOUR model choice                       yours (never overwritten)
.env              TELEGRAM_BOT_TOKEN, TELEGRAM_ALLOWED_USERS, TELEGRAM_HOME_CHANNEL (+ your keys)   yours
```

"Owned" files are replaced by `./setup.sh --only install`; everything else (memory, sessions, model, secrets) is kept.
