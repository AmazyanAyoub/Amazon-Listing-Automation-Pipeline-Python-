@echo off
cd /d "%~dp0"

echo ================================
echo  Mockup Pipeline - Running
echo ================================

if not exist "wallbuddy_venv\Scripts\python.exe" (
    echo ERROR: venv not found. Run install_packages.bat first.
    pause
    exit /b 1
)

set PYTHON=wallbuddy_venv\Scripts\python.exe

%PYTHON% main.py

echo.
echo Done! Check the Output folder for results.
pause
