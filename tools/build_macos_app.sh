#!/bin/zsh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VENV_DIR="$ROOT_DIR/.venv-mac"
DIST_DIR="$ROOT_DIR/dist"
PLATFORM_DIST_DIR="$DIST_DIR/Mac版"
RELEASE_DIR="$ROOT_DIR/release/Mac版"
BUILD_DIR="$ROOT_DIR/build/Mac版"
APP_NAME="VoxCap-macOS.app"
APP_PATH="$PLATFORM_DIST_DIR/$APP_NAME"
ZIP_PATH="$RELEASE_DIR/VoxCap-macOS-dev.zip"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "[ERROR] build_macos_app.sh 仅支持 macOS"
  exit 1
fi

if [[ ! -x "$VENV_DIR/bin/python" ]]; then
  "$ROOT_DIR/tools/setup_macos_dev.sh"
fi

"$VENV_DIR/bin/pip" install pyinstaller >/dev/null

mkdir -p "$RELEASE_DIR"
mkdir -p "$PLATFORM_DIST_DIR"
rm -rf "$APP_PATH"

echo "[INFO] 开始构建 macOS 测试版应用..."
cd "$ROOT_DIR"
"$VENV_DIR/bin/pyinstaller" \
  --noconfirm \
  --distpath "$PLATFORM_DIST_DIR" \
  --workpath "$BUILD_DIR" \
  "$ROOT_DIR/voxcap_macos.spec"

if [[ ! -d "$APP_PATH" ]]; then
  echo "[ERROR] 未生成 $APP_PATH"
  exit 1
fi

rm -f "$ZIP_PATH"
cd "$PLATFORM_DIST_DIR"
/usr/bin/ditto -c -k --sequesterRsrc --keepParent "$APP_NAME" "$ZIP_PATH"

echo "[INFO] 构建完成:"
echo "  App: $APP_PATH"
echo "  Zip: $ZIP_PATH"
