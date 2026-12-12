@echo off
title AI-Based Disaster Relief and Autonomous Routing System - Backend
echo =========================================================================
echo   Starting Disaster Relief Backend (FastAPI + YOLOv8 + Routing Engine)
echo =========================================================================
echo.
cd /d "%~dp0"
echo Starting FastAPI Backend on http://127.0.0.1:8000 ...
echo API Documentation: http://127.0.0.1:8000/docs
echo.
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
pause
