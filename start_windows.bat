@echo off
title Smart Bonafide Certificate System
echo ===================================================
echo  Smart Bonafide Certificate System - Windows Runner
echo ===================================================

cd /d "%~dp0back end"

if not exist ".venv" (
    echo [1/4] Creating Python virtual environment...
    python -m venv .venv
)

echo [2/4] Activating virtual environment...
call .venv\Scripts\activate.bat

echo [3/4] Installing required packages...
pip install -r requirements.txt

if not exist ".env" (
    echo [4/4] Creating .env from .env.example...
    copy .env.example .env >nul
    echo.
    echo IMPORTANT: Please edit "back end\.env" and add your MySQL password,
    echo then load schema.sql and run seed.py before logging in!
    notepad .env
)

echo.
echo Starting Flask server at http://127.0.0.1:5000 ...
python app.py
pause
