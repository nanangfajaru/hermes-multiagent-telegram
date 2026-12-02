#!/usr/bin/env bash
# Set up a coordinator + 2–5 agent team on Hermes Agent and Telegram.
#   ./setup.sh                 full guided setup (safe to re-run)
#   ./setup.sh --only models   one step: team | bots | ids | install | models | rules | gateway | check
set -euo pipefail
cd "$(dirname "$0")"

command -v python3 >/dev/null || { echo "python3 is required (sudo apt install python3)"; exit 1; }
python3 - <<'PY' || { echo "Python 3.9+ is required."; exit 1; }
import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)
PY

if ! python3 -c "import yaml" 2>/dev/null; then
  echo "Installing PyYAML…"
  python3 -m pip install --user --quiet pyyaml 2>/dev/null \
    || python3 -m pip install --user --quiet --break-system-packages pyyaml 2>/dev/null \
    || { command -v apt-get >/dev/null && sudo apt-get install -y python3-yaml; } \
    || { echo "Could not install PyYAML. Install it (pip install pyyaml or apt install python3-yaml) and re-run."; exit 1; }
fi

exec python3 lib/wizard.py "$@"
