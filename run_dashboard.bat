@echo off
echo =========================================
echo Starting Job Curator Orchestrator
echo =========================================

:: Check if virtual environment exists, create if not
IF NOT EXIST ".venv" (
    echo [1/3] Creating virtual environment (.venv)...
    python -m venv .venv
) ELSE (
    echo [1/3] Virtual environment found.
)

:: Activate the virtual environment
echo [2/3] Activating virtual environment and installing dependencies...
call .venv\Scripts\activate.bat
pip install -r requirements.txt

:: Run Streamlit
echo [3/3] Launching Streamlit Dashboard...
streamlit run executions/streamlit_app.py

echo.
echo Application stopped or an error occurred.
pause
