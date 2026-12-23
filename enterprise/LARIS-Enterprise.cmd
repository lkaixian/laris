@echo off
rem Opens the LARIS Enterprise window (setup, or the control panel once installed). For people who unpacked a release by hand; LARIS-Enterprise-Setup.exe makes a Start menu entry instead.
rem The window of the Docker edition, from a folder of LARIS files
start "" "%SystemRoot%\System32\conhost.exe" "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File "%~dp0windows\laris-gui.ps1"
