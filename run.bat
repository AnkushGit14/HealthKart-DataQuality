@echo off
echo ========================================================
echo Starting HealthKart Data Quality ^& SQL Repair Studio...
echo ========================================================

:: Check for python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10+ and try again.
    pause
    exit /b 1
)

:: Create virtual environment if it doesn't exist
if not exist .venv (
    echo Creating Python virtual environment in .venv...
    python -m venv .venv
)

:: Activate venv
call .venv\Scripts\activate.bat

:: Install dependencies
echo Installing requirements...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

:: Set up data directories and copy default files
echo Setting up datasets...
if not exist data\raw mkdir data\raw
if not exist data\reference mkdir data\reference

:: Copy raw and reference files to data directory if they exist in the root
if exist "customers_raw (1) (1).csv" (
    copy /Y "customers_raw (1) (1).csv" "data\raw\customers_raw.csv" >nul
)
if exist "customers_reference (1) (1).csv" (
    copy /Y "customers_reference (1) (1).csv" "data\reference\customers_reference.csv" >nul
)

:: Run streamlit app
echo Launching Streamlit web application...
streamlit run src/app.py --server.headless true

pause
