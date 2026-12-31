@echo off
title Home NOC
cd /d "%~dp0"
py -3 --version >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% --version >nul 2>nul
if errorlevel 1 (
  echo Python is not installed. Get it from https://www.python.org/downloads/ then run this again.
  pause
  exit /b
)
%PY% server.py %*
pause
