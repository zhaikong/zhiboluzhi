#!/bin/zsh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VENV_DIR="$ROOT_DIR/.venv-mac"

choose_python() {
  local candidates=(
    "${PYTHON_BIN:-}"
    "/opt/homebrew/bin/python3.11"
    "/usr/local/bin/python3.12"
    "/opt/homebrew/bin/python3.10"
    "python3.11"
    "python3.10"
    "python3"
  )

  local candidate
  for candidate in "${candidates[@]}"; do
    if [[ -n "$candidate" ]] && command -v "$candidate" >/dev/null 2>&1; then
      echo "$candidate"
      return 0
    fi
  done

  return 1
}

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "[ERROR] setup_macos_dev.sh 仅支持 macOS"
  exit 1
fi

PYTHON_CMD="$(choose_python || true)"
if [[ -z "$PYTHON_CMD" ]]; then
  echo "[ERROR] 未找到可用的 Python 3.10+，请先安装 Python 3.11"
  exit 1
fi

cd "$ROOT_DIR"

if [[ ! -d "$VENV_DIR" ]]; then
  echo "[INFO] 创建 macOS 虚拟环境: $VENV_DIR"
  "$PYTHON_CMD" -m venv "$VENV_DIR"
fi

"$VENV_DIR/bin/python" -m pip install --upgrade pip
"$VENV_DIR/bin/pip" install -r "$ROOT_DIR/requirements.txt"

if [[ "${INSTALL_PLAYWRIGHT_BROWSER:-1}" == "1" ]]; then
  echo "[INFO] 安装 Playwright Chromium 浏览器"
  if ! "$VENV_DIR/bin/python" -m playwright install chromium; then
    echo "[WARN] Playwright Chromium 安装失败，北京时间校准片头功能可能暂不可用（应用仍可启动）"
  fi
fi

echo "[INFO] macOS 开发运行环境已准备完成"
echo "[INFO] 运行命令: $ROOT_DIR/tools/run_macos_dev.sh"
