#!/usr/bin/env bash
# ==============================================================================
# Prendi_info V2 - Avvio Database Centrale e Statistiche (100% Locale su JSON)
# Porta: 8003 | Deduplicazione Avanzata e Report Anti-Doppioni
# ==============================================================================

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

PORT=${PORT:-8003}
echo "=================================================================="
echo "  PRENDI_INFO V2 - DATABASE CENTRALE & STATISTICHE               "
echo "  URL: http://127.0.0.1:${PORT}                                   "
echo "  Database Locale Immediato: ${DIR}/archivio_centrale.json        "
echo "=================================================================="

# Libera la porta 8003 se occupata da una vecchia istanza residua
if command -v fuser >/dev/null 2>&1; then
    fuser -k ${PORT}/tcp 2>/dev/null || true
elif command -v lsof >/dev/null 2>&1; then
    lsof -ti:${PORT} | xargs kill -9 2>/dev/null || true
fi

# Individua l'interprete Python migliore e valido disponibile
PYTHON_BIN=""
if [ -x "../../.venv/bin/python" ] && ../../.venv/bin/python -c "exit(0)" 2>/dev/null; then
    PYTHON_BIN="../../.venv/bin/python"
elif [ -x "../.venv/bin/python" ] && ../.venv/bin/python -c "exit(0)" 2>/dev/null; then
    PYTHON_BIN="../.venv/bin/python"
elif [ -x ".venv/bin/python" ] && .venv/bin/python -c "exit(0)" 2>/dev/null; then
    PYTHON_BIN=".venv/bin/python"
elif command -v python3 >/dev/null 2>&1 && python3 -c "exit(0)" 2>/dev/null; then
    PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1 && python -c "exit(0)" 2>/dev/null; then
    PYTHON_BIN="python"
fi

if [ -z "$PYTHON_BIN" ]; then
    echo "=================================================================="
    echo "  [AVVISO] Python non e' installato o non trovato su questo computer."
    echo "  Apertura della versione Web Stand-Alone nel browser..."
    echo "=================================================================="
    if command -v xdg-open > /dev/null 2>&1; then
        nohup xdg-open "${DIR}/static/index.html" </dev/null >/dev/null 2>&1 &
    elif command -v open > /dev/null 2>&1; then
        nohup open "${DIR}/static/index.html" </dev/null >/dev/null 2>&1 &
    fi
    exit 0
fi

# Avvio del server in background completamente disconnesso dal terminale
export PORT=$PORT
if command -v setsid >/dev/null 2>&1; then
    setsid "$PYTHON_BIN" -u main.py </dev/null >"${DIR}/server.log" 2>&1 &
    SERVER_PID=$!
else
    nohup "$PYTHON_BIN" -u main.py </dev/null >"${DIR}/server.log" 2>&1 &
    SERVER_PID=$!
fi
disown "$SERVER_PID" 2>/dev/null || true
echo "$SERVER_PID" > "${DIR}/server.pid"

# Attendi fino a 3 secondi che il server risponda su HTTP prima di aprire il browser
READY=0
for i in {1..30}; do
    if curl -s "http://127.0.0.1:${PORT}/api/db-status" >/dev/null 2>&1; then
        READY=1
        break
    fi
    sleep 0.1
done

if [ $READY -eq 0 ]; then
    echo "=================================================================="
    echo "  [ERRORE] Il server non risponde sulla porta ${PORT}."
    cat "${DIR}/server.log" 2>/dev/null
    echo "  Apertura della versione Web Stand-Alone nel browser..."
    echo "=================================================================="
    if command -v xdg-open > /dev/null 2>&1; then
        nohup xdg-open "${DIR}/static/index.html" </dev/null >/dev/null 2>&1 &
    fi
    exit 1
fi

echo "=================================================================="
echo "  [OK] Server Database Centrale V2 ATTIVO in background! (PID: ${SERVER_PID})"
echo "  Indirizzo: http://127.0.0.1:${PORT}"
echo "  Apertura del browser in corso..."
echo "  Per arrestare il server: ./ferma_centrale.sh"
echo "  IL TERMINALE PUO' ESSERE CHIUSO SUBITO."
echo "=================================================================="

# Apertura automatica e disconnessa del browser
URL="http://127.0.0.1:${PORT}"
if command -v xdg-open > /dev/null 2>&1; then
    nohup xdg-open "$URL" </dev/null >/dev/null 2>&1 &
elif command -v gio > /dev/null 2>&1; then
    nohup gio open "$URL" </dev/null >/dev/null 2>&1 &
elif command -v open > /dev/null 2>&1; then
    nohup open "$URL" </dev/null >/dev/null 2>&1 &
fi

exit 0
