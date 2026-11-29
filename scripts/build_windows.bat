@echo off
REM ==============================================================================
REM JobPilot Desktop - Windows Distribution Build Script (v0.1.0-beta.1)
REM ==============================================================================
echo === Building JobPilot Desktop (Windows x64) ===

set VENV_PYTHON=.venv\Scripts\python.exe
if not exist "%VENV_PYTHON%" (
    echo [.venv not found] Creating virtual environment .venv using system Python...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Python is not installed or not in PATH. Please install Python 3.11+.
        exit /b 1
    )
    echo Installing dependencies from requirements.txt...
    "%VENV_PYTHON%" -m pip install --upgrade pip
    "%VENV_PYTHON%" -m pip install -r requirements.txt
)

REM Ensure pyinstaller is installed
"%VENV_PYTHON%" -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller in virtualenv...
    "%VENV_PYTHON%" -m pip install pyinstaller
)

REM Clean prior build artifacts
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

REM Run PyInstaller build
echo Running PyInstaller build...
"%VENV_PYTHON%" -m PyInstaller --clean --noconfirm JobPilot.spec

if not exist "dist\JobPilot" (
    echo ERROR: Build failed; dist\JobPilot directory was not created.
    exit /b 1
)

"%VENV_PYTHON%" scripts\package_windows.py
if errorlevel 1 (
    echo ERROR: Windows packaging failed.
    exit /b 1
)

echo === Build Complete! ===
exit /b 0
