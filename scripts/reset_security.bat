@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found: .venv\Scripts\python.exe
    echo Run this from the project root after creating .venv.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m src.main --reset-security
pause
