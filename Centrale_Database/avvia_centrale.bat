@echo off
REM ==============================================================================
REM Prendi_info V2 - Avvio Database Centrale Windows (100% Stand-Alone su File JSON)
REM Porta: 8003
REM ==============================================================================

cd /d "%~dp0"
echo ==================================================================
echo   PRENDI_INFO V2 - DATABASE CENTRALE ^& STATISTICHE
echo   Database Locale su File JSON: archivio_centrale.json
echo   Porta: 8003
echo ==================================================================

REM 1. Individua interprete Python (python, py launcher o .venv)
set PYTHON_CMD=
if exist "..\..\.venv\Scripts\python.exe" (
    "..\..\.venv\Scripts\python.exe" -c "exit(0)" >nul 2>&1
    if not errorlevel 1 set PYTHON_CMD="..\..\.venv\Scripts\python.exe"
)
if "%PYTHON_CMD%"=="" if exist "..\.venv\Scripts\python.exe" (
    "..\.venv\Scripts\python.exe" -c "exit(0)" >nul 2>&1
    if not errorlevel 1 set PYTHON_CMD="..\.venv\Scripts\python.exe"
)
if "%PYTHON_CMD%"=="" if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "exit(0)" >nul 2>&1
    if not errorlevel 1 set PYTHON_CMD=".venv\Scripts\python.exe"
)
if "%PYTHON_CMD%"=="" (
    python --version >nul 2>&1
    if not errorlevel 1 set PYTHON_CMD=python
)
if "%PYTHON_CMD%"=="" (
    py --version >nul 2>&1
    if not errorlevel 1 set PYTHON_CMD=py -3
)

if "%PYTHON_CMD%"=="" (
    echo.
    echo [AVVISO] Python non e' installato su questo computer.
    echo Apertura immediata della versione Web Stand-Alone nel browser...
    echo.
    start "" "%~dp0static\index.html"
    timeout /t 3 >nul
    exit /b 0
)

REM 2. Avvio server locale su porta 8003 con apertura automatica del browser
set PORT=8003
echo.
echo Interprete Python rilevato: %PYTHON_CMD%
echo Avvio Database Centrale V2 su http://127.0.0.1:8003 ...
echo Tutti i dati vengono salvati immediatamente in:
echo   "%~dp0archivio_centrale.json"
echo.
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8003"
%PYTHON_CMD% main.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [AVVISO] Apertura automatica della versione Web Stand-Alone nel browser...
    start "" "%~dp0static\index.html"
    pause
)
