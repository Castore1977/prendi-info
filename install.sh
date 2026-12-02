#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"

echo "=== Prendi_info V2 — Installer ==="

if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: python3 is required (Python 3.10+)." >&2
    exit 1
fi

if [[ ! -d "$VENV_DIR" ]]; then
    echo "[1/3] Creating virtual environment in $VENV_DIR..."
    python3 -m venv "$VENV_DIR"
else
    echo "[1/3] Virtual environment already exists in $VENV_DIR."
fi

echo "[2/3] Installing Python dependencies..."
"$VENV_DIR/bin/python" -m pip install --upgrade pip >/dev/null
"$VENV_DIR/bin/pip" install -r "$SCRIPT_DIR/requirements.txt"

echo "[3/3] Setting executable permissions..."
chmod +x "$SCRIPT_DIR/avvia_centrale_v2.sh" \
         "$SCRIPT_DIR/Centrale_Database/avvia_centrale.sh" \
         "$SCRIPT_DIR/Centrale_Database/ferma_centrale.sh" \
         "$SCRIPT_DIR/uninstall.sh"

echo ""
echo "Installation complete!"
echo "Stand Station (Zero-Install): open Postazione_Stand_HTML/Prendi_Info_Stand.html in any browser"
echo "Central Database Server:      ./avvia_centrale_v2.sh"
