@echo off
cd /d "%~dp0"
if "%~1"=="" (
  echo Usage: start_cli.bat path\to\task.pdf
  pause
  exit /b 1
)
uv run agent --pdf "%~1"
pause
