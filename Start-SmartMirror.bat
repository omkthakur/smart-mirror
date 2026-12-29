@echo off
rem Double-click to install (first run), start and open Smart Mirror.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\launch.ps1"
if errorlevel 1 echo. & echo Smart Mirror could not start. Read the message above.
echo.
pause
