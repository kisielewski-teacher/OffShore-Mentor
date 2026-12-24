@echo off
REM Batch wrapper to run the PowerShell build script (entry point: launcher.py).
set ONEFILE=
if "%1"=="onefile" set ONEFILE=-OneFile
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build_exe.ps1" %ONEFILE%
echo Build script finished.
