@echo off
title Facial Attendance System — Web GUI
echo ============================================================
echo   Facial Attendance System — FaceNet + MTCNN + XAI
echo   ERP  /  WhatsApp  /  HOD Reports
echo ============================================================
echo.
python --version >nul 2>&1
if %errorlevel% neq 0 (
  echo ERROR: Python not found. Install from https://python.org
  pause & exit /b 1
)
python start.py
echo.
echo Server stopped. Press any key to exit.
pause >nul
