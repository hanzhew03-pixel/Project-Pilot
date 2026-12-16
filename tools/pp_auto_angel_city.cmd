@echo off
where pythonw >nul 2>nul
if errorlevel 1 (
  start "" python "%~dp0pp_auto_angel_city.py"
) else (
  start "" pythonw "%~dp0pp_auto_angel_city.py"
)
