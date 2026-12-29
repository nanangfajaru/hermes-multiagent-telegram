# Step 2 · Telegram

Make one group and one bot per member (coordinator + each agent). About 2 minutes per bot.

## 2.1 Create the group

A normal Telegram group (e.g. "Ops Room") with the people who should talk to the team.

## 2.2 Create each bot, in this order

In a chat with **@BotFather**, for every member:

1. `/newbot` → display name, e.g. `Flood Agent (Banyu)` → username ending in `bot`, e.g. `ops_banyu_bot`
2. Keep the **token** for step 3. It is a password: paste it only into `./setup.sh` (input is hidden), never into a chat or screenshot.
3. `/setprivacy` → pick the bot → **Disable**
4. **Only now** add the bot to the group.

The order matters: Telegram applies the privacy setting when a bot **joins** a group. With privacy on, "Banyu, …" never
reaches Banyu. If you added a bot too early, remove it from the group and add it again.

That's all for this step. Your user ID and the group ID are detected by `./setup.sh` in step 3.

Next: [Step 3 · Setup Hermes](03-setup-hermes.md)

---

### Good to know

- **No bot yet for an agent?** Press Enter at its token prompt. The coordinator speaks for it (labelled with its name) until you add one with `./setup.sh --only bots`.
- **Bots don't hear bots.** Telegram never delivers one bot's messages to another. The `teamwork` plugin relays team conversations for them (see [How it works](04-how-it-works.md)).
- **Your user ID by hand:** message **@userinfobot**. Only IDs in `allowed_users` can talk to the bots; add teammates the same way.
- **Group ID by hand** (if auto-detection fails, e.g. *409 Conflict* because the gateway is running: `hermes gateway stop` first):

  ```bash
  read -s TOKEN      # paste the coordinator token, Enter (hidden)
  curl -s "https://api.telegram.org/bot$TOKEN/getUpdates" | grep -o '"chat":{"id":-[0-9]*' | sort -u
  ```
