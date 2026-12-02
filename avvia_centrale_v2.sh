#!/usr/bin/env bash
# ==============================================================================
# Prendi_info V2 - Launcher Rapido Database Centrale
# Porta: 8003
# ==============================================================================

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "${DIR}/Centrale_Database/avvia_centrale.sh" "$@"
