@echo off
rem LARIS Enterprise without the window, for scripts: laris.cmd help
setlocal
set /p V=<"%~dp0current"
"%~dp0versions\%V%\runtime\python.exe" -X utf8 "%~dp0versions\%V%\enterprise\win.py" %*
