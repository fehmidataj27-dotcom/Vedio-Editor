@echo off
setlocal
title AutoCut Studio - Launcher

echo ========================================================
echo               AutoCut Studio Launcher
echo ========================================================

cd /d "%~dp0"

echo Starting FastAPI Backend Service on http://127.0.0.1:8000...
start "AutoCut Studio Backend" cmd /k "cd backend && python\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

timeout /t 2 /nobreak >nul

echo Starting Vite Frontend Service on http://127.0.0.1:5173...
start "AutoCut Studio Frontend" cmd /k "cd frontend && npm run dev"

timeout /t 3 /nobreak >nul

echo Launching default browser...
start http://127.0.0.1:5173

echo.
echo ========================================================
echo AutoCut Studio is now running!
echo Backend:  http://127.0.0.1:8000
echo Frontend: http://127.0.0.1:5173
echo ========================================================
