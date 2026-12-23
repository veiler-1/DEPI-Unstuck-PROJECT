@echo off
title UNSTUCK - Local Launcher
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8

echo ========================================================
echo   UNSTUCK PLATFORM - LOCAL FULL STACK LAUNCHER
echo   Frontend (React/Vite) + Backend (FastAPI Scrapers) + n8n
echo ========================================================
echo.

:: Ensure Node is in PATH
set "PATH=C:\Program Files\nodejs;%PATH%"

:: 1. Launch FastAPI Backend in a separate window (0.0.0.0 so localhost & n8n Docker container can both reach it)
echo [1/3] Starting Local Backend API (Port 8000)...
start "UNSTUCK Backend API (Port 8000)" cmd /k "cd /d ""%~dp0Scraping\scraper\Scrapers"" && (py -m uvicorn main:app --host 0.0.0.0 --port 8000 || python -m uvicorn main:app --host 0.0.0.0 --port 8000)"

:: Give backend 3 seconds to initialize
timeout /t 3 /nobreak >nul

:: 2. Launch browser
echo [2/3] Launching Web Interface...
start http://localhost:5173

:: 3. Launch Frontend dev server
echo [3/3] Starting Frontend Dev Server (Port 5173)...
echo.
echo ========================================================
echo   UNSTUCK is running locally!
echo   - Frontend: http://localhost:5173
echo   - API Docs: http://localhost:8000/docs
echo   - n8n Flow: http://localhost:5678
echo ========================================================
echo.
if not exist node_modules (
  echo Installing frontend dependencies for first run...
  call npm ci
)
call npm run dev
pause
