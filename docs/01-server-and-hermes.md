# 01 · Server and Hermes Agent

## The server

Any always-on Linux machine you can SSH into: a small VPS (1 vCPU / 1–2 GB RAM is enough — the models run in the cloud),
a home server, or WSL2 on Windows. The bots only make outgoing connections (Telegram long polling), so no open ports or domain are needed.

```bash
ssh user@your-server
sudo apt update && sudo apt install -y git curl python3 python3-pip   # Debian/Ubuntu
```

## Install Hermes Agent

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
source ~/.bashrc          # or open a new SSH session so `hermes` is on PATH
hermes --version
```

`./setup.sh` offers to run this installer for you if `hermes` is missing.

You do **not** need to run `hermes setup` or pick a model for the default profile: this repo creates one profile per team
member and you choose the model for each of them in step 5.

## Profiles in one minute

A Hermes *profile* is an isolated agent: its own personality (`SOUL.md`), config, memory, sessions, plugins, cron jobs and
`.env` secrets, stored in `~/.hermes/profiles/<name>/`. This repo creates one per member, named `<slug>-<id>`
(e.g. `ops-aang`, `ops-banyu`), and installs a shortcut command with the same name:

```bash
hermes profile list
ops-banyu chat              # same as: hermes -p ops-banyu chat
hermes -p ops-banyu model   # change Banyu's model
```

## Get this repo

```bash
git clone https://github.com/nanangfajaru/hermes-multiagent-telegram.git
cd hermes-multiagent-telegram
./setup.sh
```

## Updating later

```bash
cd hermes-multiagent-telegram && git pull
./setup.sh --only install      # re-applies SOUL, plugin and scripts; keeps models, tokens and memory
hermes gateway restart
```
