#!/bin/zsh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VENV_DIR="$ROOT_DIR/.venv-mac"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "[ERROR] run_macos_dev.sh 仅支持 macOS"
  exit 1
fi

if [[ ! -x "$VENV_DIR/bin/python" ]]; then
  "$ROOT_DIR/tools/setup_macos_dev.sh"
fi

cd "$ROOT_DIR"
exec "$VENV_DIR/bin/python" "$ROOT_DIR/main.py" "$@"
