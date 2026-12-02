@echo off
REM ==============================================================================
REM Prendi_info V2 - Arresto Database Centrale Windows
REM Porta: 8003
REM ==============================================================================
cd /d "%~dp0"
echo Arresto Database Centrale V2 in corso (porta 8003)...

for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8003 ^| findstr LISTENING') do (
    taskkill /F /PID %%a >nul 2>&1
)

echo [OK] Database Centrale V2 fermato con successo.
timeout /t 2 >nul
