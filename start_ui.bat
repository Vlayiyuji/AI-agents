@echo off
cd /d "%~dp0"
uv sync --group dev
uv run streamlit run src/agent/ui.py
pause
