@echo off
setlocal enabledelayedexpansion
title AI-Based Disaster Relief and Autonomous Routing System - Backend
echo =========================================================================
echo   Starting Disaster Relief Backend (FastAPI + YOLOv8 + Routing Engine)
echo =========================================================================
echo.
cd /d "%~dp0"

REM Create .env templates if missing (e.g. fresh GitHub clone)
if not exist ".env" if exist ".env.example" (
    copy ".env.example" ".env" >nul
    echo Created .env from .env.example
)
if not exist "backend\.env" if exist "backend\.env.example" (
    copy "backend\.env.example" "backend\.env" >nul
    echo Created backend\.env from backend\.env.example ^(add your LLM_API_KEY if using Gemini/OpenAI^)
)

REM Pick Python interpreter (prefer active virtualenv or local .venv)
set "PY_BIN="
if defined VIRTUAL_ENV if exist "%VIRTUAL_ENV%\Scripts\python.exe" set "PY_BIN=%VIRTUAL_ENV%\Scripts\python.exe"
if not defined PY_BIN if exist ".venv\Scripts\python.exe" set "PY_BIN=.venv\Scripts\python.exe"
if not defined PY_BIN (
    where python >nul 2>nul
    if %errorlevel%==0 (
        set "PY_BIN=python"
    ) else (
        where py >nul 2>nul
        if %errorlevel%==0 (
            set "PY_BIN=py -3"
        ) else (
            echo Error: Python 3.10+ was not found. Please install Python from https://www.python.org/downloads/
            pause
            exit /b 1
        )
    )
)

REM Install dependencies automatically if uvicorn is missing
%PY_BIN% -c "import uvicorn" >nul 2>nul
if not %errorlevel%==0 (
    echo Installing backend dependencies from backend\requirements.txt...
    %PY_BIN% -m pip install -r "backend\requirements.txt"
)

echo Starting FastAPI Backend on http://127.0.0.1:8000 ...
echo API Documentation: http://127.0.0.1:8000/docs
echo.
%PY_BIN% -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
pause
