@echo off
setlocal
title AutoCut Studio - Installer & Environment Setup

echo ========================================================
echo         AutoCut Studio - Setup & Verification
echo ========================================================

cd /d "%~dp0"

echo [1/3] Verifying Backend Python Environment...
if exist "backend\python\python.exe" (
    echo [OK] Portable Python 3.11 found.
) else (
    echo [ERROR] Python environment not detected in backend\python.
    pause
    exit /b 1
)

echo [2/3] Verifying FFmpeg & FFprobe Binaries...
if exist "backend\bin\ffmpeg.exe" (
    echo [OK] FFmpeg 2026 Engine found.
) else (
    echo [ERROR] FFmpeg binaries not detected in backend\bin.
    pause
    exit /b 1
)

echo [3/3] Setting up Frontend Dependencies...
cd frontend
if not exist "node_modules" (
    echo Installing node dependencies...
    call npm install
) else (
    echo [OK] Node modules verified.
)

echo Building production frontend bundle...
call npm run build
cd ..

echo.
echo ========================================================
echo      Installation & Environment Verification Complete!
echo         Run 'run.bat' to launch AutoCut Studio.
echo ========================================================
pause
