@echo off
echo Installing required packages...
pip install -r requirements.txt
echo.
echo Starting Dashboard...
streamlit run app.py
pause