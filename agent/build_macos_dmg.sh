#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

PYINSTALLER_BIN="${PYINSTALLER_BIN:-pyinstaller}"
if ! command -v "$PYINSTALLER_BIN" >/dev/null 2>&1; then
  echo "Installing PyInstaller into agent/.venv..."
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install pyinstaller
  PYINSTALLER_BIN=".venv/bin/pyinstaller"
fi

rm -rf build dist dmg_staging WorkPulseAgent.dmg
"$PYINSTALLER_BIN" --windowed --noconfirm --name WorkPulseAgent agent.py

mkdir -p dmg_staging
cp -R dist/WorkPulseAgent.app dmg_staging/
ln -s /Applications dmg_staging/Applications

hdiutil create -volname "WorkPulse" -srcfolder dmg_staging -ov -format UDZO WorkPulseAgent.dmg
rm -rf dmg_staging

echo "Built $SCRIPT_DIR/WorkPulseAgent.dmg"
