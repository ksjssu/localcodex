@echo off
setlocal
title Signal Lab
echo Starting Signal Lab...
wsl.exe --distribution Ubuntu-22.04 --cd "%~dp0." --exec /bin/bash research_assistant/start.sh
if errorlevel 1 (
 echo Signal Lab could not start. See the messages above.
 pause
 exit /b 1
)
if /i not "%~1"=="check" start "" "http://127.0.0.1:8765/"
