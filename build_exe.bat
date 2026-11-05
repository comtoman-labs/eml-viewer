@echo off
setlocal
title Build EML Viewer Single EXE

echo ========================================================
echo   EML Viewer - Building Standalone Single EXE File
echo ========================================================
echo.

set "PYINSTALLER=D:\workspace\venv_com\Scripts\pyinstaller.exe"

if not exist "%PYINSTALLER%" (
    if exist "venv\Scripts\pyinstaller.exe" set "PYINSTALLER=venv\Scripts\pyinstaller.exe"
)
if not exist "%PYINSTALLER%" (
    if exist ".venv\Scripts\pyinstaller.exe" set "PYINSTALLER=.venv\Scripts\pyinstaller.exe"
)
if not exist "%PYINSTALLER%" set "PYINSTALLER=pyinstaller"

cd /d "%~dp0"

echo [1/2] Cleaning previous build files...
if exist "build" rmdir /s /q "build" 2>nul

echo [2/2] Packaging single standalone EXE (--onefile)...
echo       Packaging Python runtime, PySide6, Chromium WebEngine, and styles.
echo       This usually takes about 1-2 minutes. Please wait...
echo.

"%PYINSTALLER%" --noconsole --name "EmlViewer" --icon="icon.ico" --onefile --add-data "icon.ico;." --clean -y main.py

if errorlevel 1 (
    echo.
    echo [FAILED] Build failed with errors.
    pause
    exit /b 1
)

echo.
echo ========================================================
echo [SUCCESS] Single standalone executable built successfully!
echo File location: dist\EmlViewer.exe
echo ========================================================
echo.

if exist "%~dp0dist" (
    explorer.exe "%~dp0dist"
)

pause
exit /b 0

