@echo off
title Suno Profile Song Extractor
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows-menu.ps1"
if errorlevel 1 (
  echo.
  echo The menu closed with an error.
  pause
)
