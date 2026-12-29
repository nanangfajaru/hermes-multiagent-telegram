# 02 · Telegram bots and the team group

You need **one bot per member** (coordinator + each agent) and **one group** where all of them and your people meet.

## 1. Create the group

In Telegram create a normal group (e.g. "Ops Room") with the people who should talk to the team.

## 2. Create each bot — order matters

For every member, in a chat with **@BotFather**:

1. `/newbot` → display name, e.g. `Flood Agent (Banyu)` → username ending in `bot`, e.g. `ops_banyu_bot`
2. copy the **token** — it is a password. Paste it only into `./setup.sh` (input is hidden). Never into a chat or a screenshot.
3. `/setprivacy` → pick the bot → **Disable**
4. **only now** add the bot to the group

Why the order: Telegram applies the privacy setting at the moment a bot **joins** a group. With privacy enabled a bot only
sees commands and replies to itself, so "Banyu, …" would never reach Banyu. If you added a bot before disabling privacy,
remove it from the group and add it again.

Optional but nice: `/setuserpic` and `/setdescription` for each bot.

An agent may stay **without a bot** for now (press Enter at its token prompt). The coordinator then speaks for it in team
conversations, labelled with the agent's name. Give it a bot later with `./setup.sh --only bots`.

## 3. Your user ID

Message **@userinfobot** (or @RawDataBot) — it replies with your numeric ID. Only IDs listed in `allowed_users` can talk to
the bots. Add teammates the same way (comma-separated).

## 4. The group ID

`./setup.sh` finds it for you: it asks you to send `/hello@<coordinator_bot>` in the group and reads it back. Group IDs look
like `-1001234567890`.

If the gateway is already running it "owns" the coordinator bot and Telegram answers *409 Conflict*. Stop it for a moment
(`hermes gateway stop`), let the script read the ID, then continue — step 7 starts it again.

Manual way:

```bash
read -s TOKEN      # paste the coordinator token, Enter (hidden)
curl -s "https://api.telegram.org/bot$TOKEN/getUpdates" | grep -o '"chat":{"id":-[0-9]*' | sort -u
```

## 5. Bots and other bots

Telegram does **not** deliver one bot's messages to another bot. That is why agents never "hear" each other directly;
the `teamwork` plugin relays team conversations for them (see [How it works](04-how-it-works.md)).
