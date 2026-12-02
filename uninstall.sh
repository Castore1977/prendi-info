#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"

echo "=== Prendi_info V2 — Uninstaller ==="

if [[ -x "$SCRIPT_DIR/Centrale_Database/ferma_centrale.sh" ]]; then
    "$SCRIPT_DIR/Centrale_Database/ferma_centrale.sh" >/dev/null 2>&1 || true
fi

if [[ -d "$VENV_DIR" ]]; then
    echo "Removing virtual environment: $VENV_DIR"
    rm -rf "$VENV_DIR"
else
    echo "No virtual environment found at $VENV_DIR."
fi

find "$SCRIPT_DIR" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true

echo "Uninstall complete."
echo "Note: Your local databases (archivio_centrale.json / data/) were NOT deleted."
