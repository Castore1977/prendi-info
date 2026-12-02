#!/usr/bin/env bash
# ==============================================================================
# Prendi_info V2 - Arresto Database Centrale
# Porta: 8003
# ==============================================================================

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT=${PORT:-8003}

echo "Arresto Centrale Database V2 in corso (porta ${PORT})..."

# 1. Termina con PID salvato
if [ -f "${DIR}/server.pid" ]; then
    PID=$(cat "${DIR}/server.pid" 2>/dev/null)
    if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
        kill "$PID" 2>/dev/null || true
        sleep 0.5
        if kill -0 "$PID" 2>/dev/null; then
            kill -9 "$PID" 2>/dev/null || true
        fi
    fi
    rm -f "${DIR}/server.pid"
fi

# 2. Chiudi processi residui sulla porta se presenti
if command -v fuser >/dev/null 2>&1; then
    fuser -k ${PORT}/tcp 2>/dev/null || true
elif command -v lsof >/dev/null 2>&1; then
    lsof -ti:${PORT} | xargs kill -9 2>/dev/null || true
fi

echo "[OK] Centrale Database V2 fermata."
