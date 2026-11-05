@echo off
set "PYTHONIOENCODING=utf-8"
set "PYTHON_EXE="

if exist "D:\workspace\venv_com\Scripts\pythonw.exe" set "PYTHON_EXE=D:\workspace\venv_com\Scripts\pythonw.exe"
if not defined PYTHON_EXE if exist "D:\workspace\venv_com\Scripts\python.exe" set "PYTHON_EXE=D:\workspace\venv_com\Scripts\python.exe"
if not defined PYTHON_EXE if exist "venv\Scripts\pythonw.exe" set "PYTHON_EXE=venv\Scripts\pythonw.exe"
if not defined PYTHON_EXE if exist ".venv\Scripts\pythonw.exe" set "PYTHON_EXE=.venv\Scripts\pythonw.exe"
if not defined PYTHON_EXE if exist "venv\Scripts\python.exe" set "PYTHON_EXE=venv\Scripts\python.exe"
if not defined PYTHON_EXE if exist ".venv\Scripts\python.exe" set "PYTHON_EXE=.venv\Scripts\python.exe"
if not defined PYTHON_EXE set "PYTHON_EXE=pythonw"

cd /d "%~dp0"
start "" "%PYTHON_EXE%" main.py %*
exit

