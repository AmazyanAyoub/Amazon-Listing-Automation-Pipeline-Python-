@echo off
cd /d "%~dp0"

echo ================================
echo  Step 2 - Install Packages
echo ================================

set PYENV_HOME=%~dp0pyenv-win
set PYTHON311=%PYENV_HOME%\versions\3.11.9\python.exe
set PYTHON=%~dp0wallbuddy_venv\Scripts\python.exe

if not exist "%PYTHON311%" (
    echo ERROR: Python 3.11 not found. Run install_python.bat first.
    pause
    exit /b 1
)

if not exist "%PYTHON%" (
    echo Creating virtual environment...
    "%PYTHON311%" -m venv "%~dp0wallbuddy_venv"
    if errorlevel 1 ( echo ERROR: Failed to create venv. & pause & exit /b 1 )
) else (
    echo venv already exists, skipping.
)

echo Upgrading pip...
"%PYTHON%" -m pip install --quiet --upgrade pip

echo Installing dependencies...
"%PYTHON%" -m pip install --quiet pillow numpy opencv-python psd-tools python-dotenv openai openpyxl boto3 scipy aggdraw
if errorlevel 1 ( echo ERROR: Failed to install dependencies. & pause & exit /b 1 )

echo.
echo ================================
echo  All packages installed!
echo  Run run.bat to process orders.
echo ================================
pause
