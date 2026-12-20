@echo off
setlocal
title AgriInsight Analytics - Launcher
cd /d "%~dp0"

echo ============================================================
echo   AgriInsight Analytics
echo   Agricultural Data Analytics ^& Crop Productivity System
echo ============================================================
echo.

set "PY_CMD="
if exist ".venv\Scripts\python.exe" (
    set "PY_CMD=%~dp0.venv\Scripts\python.exe"
) else if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PY_CMD=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
) else (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        echo %%P | findstr /i "WindowsApps" >nul
        if errorlevel 1 (
            if not defined PY_CMD set "PY_CMD=%%P"
        )
    )
)

if not defined PY_CMD (
    echo [ERROR] Python executable not found. Please install Python 3.11+ or create .venv.
    pause
    exit /b 1
)

"%PY_CMD%" "%~dp0launch.py"
if errorlevel 1 (
    echo.
    echo [ERROR] AgriInsight Analytics exited with an error.
    pause
)
