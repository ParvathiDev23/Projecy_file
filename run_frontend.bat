@echo off
setlocal
title AI-Based Disaster Relief and Autonomous Routing System - Frontend
echo =========================================================================
echo   Starting Disaster Relief Frontend (Vite + React)
echo =========================================================================
echo.
cd /d "%~dp0frontend"

where npm >nul 2>nul
if not %errorlevel%==0 (
    echo Error: npm was not found. Please install Node.js 18+ from https://nodejs.org/
    pause
    exit /b 1
)

REM Create frontend\.env if missing
if not exist ".env" (
    > ".env" (
        echo VITE_API_BASE_URL=http://localhost:8000
        echo VITE_MAP_TILE_URL=https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}
    )
    echo Created frontend\.env
)

REM Install frontend dependencies if missing
if not exist "node_modules" (
    echo Installing frontend dependencies...
    call npm install
)

echo Starting Vite Frontend on http://localhost:5173 ...
echo.
call npm run dev
pause
