@echo off
setlocal
set PYTHONUTF8=1
py -3 "%~dp0workbench.py" --demo
if errorlevel 1 pause
