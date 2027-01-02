@echo off
rem DRAFT: looks at LARIS Community with sample data. Add -Plan free, -Plan pro or -Setup for the others.
start "" powershell -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File "%~dp0enterprise\windows\community-preview.ps1" %*
