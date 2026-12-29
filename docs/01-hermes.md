# Step 1 · Hermes

Get a server and install Hermes Agent. About 5 minutes.

## 1.1 A server

Any always-on Linux machine you can SSH into: a small VPS (1 vCPU / 1–2 GB RAM is enough, the models run in the cloud),
a home server, or WSL2 on Windows. The bots only make outgoing connections, so no open ports or domain are needed.

```bash
ssh user@your-server
sudo apt update && sudo apt install -y git curl python3 python3-pip   # Debian/Ubuntu
```

## 1.2 Install Hermes Agent

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
source ~/.bashrc          # or open a new SSH session so `hermes` is on PATH
hermes --version
```

That's all for this step. You do **not** need `hermes setup` or a model for the default profile: step 3 creates one
profile per team member and asks for the models. (If you skip this step, `./setup.sh` offers to run the installer for you.)

Next: [Step 2 · Telegram](02-telegram.md)

---

### Good to know: profiles

A Hermes *profile* is an isolated agent: its own personality (`SOUL.md`), config, memory, plugins, cron jobs and `.env`
secrets, stored in `~/.hermes/profiles/<name>/`. This repo creates one per member, named `<slug>-<id>` (e.g. `ops-aang`,
`ops-banyu`), and a shortcut command with the same name:

```bash
hermes profile list         # every member, its model and gateway state
ops-banyu chat              # same as: hermes -p ops-banyu chat
```
