@echo off
title PhantomWall-X Launcher

echo ===============================
echo Starting PhantomWall-X System
echo ===============================

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo Python is not installed!
    pause
    exit
)

:: Install dependencies if needed
pip show paramiko >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    pip install -r requirements.txt
)

:: Start Honeypot (correct path)
echo Starting SSH Honeypot...
start cmd /k python honeypots\ssh\server.py

:: Wait before dashboard
timeout /t 3 >nul

:: Start Dashboard
echo Starting Dashboard...
start cmd /k streamlit run dashboard.py
timeout /t 2 >nul
start http://localhost:8501

echo ===============================
echo System Launched Successfully!
echo ===============================

pause