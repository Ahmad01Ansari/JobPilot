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

if exist "dist\JobPilot" (
    for /f "tokens=*" %%i in ('"%VENV_PYTHON%" -c "import app.version; print(app.version.__version__)"') do set APP_VERSION=%%i
    if "%APP_VERSION%"=="" set APP_VERSION=0.4.9-beta

    echo Packaging portable zip distribution...
    powershell -Command "Compress-Archive -Path dist\JobPilot\* -DestinationPath dist\JobPilot-v%APP_VERSION%-windows-x64.zip -Force"

    REM Build Inno Setup Windows installer (.exe) if ISCC is available
    set "ISCC_EXE="
    where iscc >nul 2>&1
    if not errorlevel 1 (
        for /f "delims=" %%p in ('where iscc') do set "ISCC_EXE=%%p"
    )
    if "%ISCC_EXE%"=="" if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" (
        set "ISCC_EXE=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    )
    if not "%ISCC_EXE%"=="" (
        echo Building Inno Setup installer...
        "%ISCC_EXE%" "/DAppVersion=%APP_VERSION%" scripts\installer_windows.iss
        if errorlevel 1 (
            echo ERROR: Inno Setup installer compilation failed.
            exit /b 1
        )
        echo === Installer created: dist\JobPilot-Setup-v%APP_VERSION%-windows-x64.exe ===
    ) else (
        echo [Notice] Inno Setup (ISCC.exe) not found; skipped .exe installer creation.
    )

    echo === Build Complete! ===
) else (
    echo ERROR: Build failed; dist\JobPilot directory was not created.
    exit /b 1
)
