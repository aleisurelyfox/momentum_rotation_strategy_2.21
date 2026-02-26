@echo off
cd /d "c:\Users\WKY\Documents\trae_projects\strategy backtesting\momentum_rotation_strategy_2.21"
echo [%date% %time%] Starting data update... >> update_log.txt
python data/data_updater.py >> update_log.txt 2>&1
echo [%date% %time%] Update finished. >> update_log.txt
echo -------------------------------- >> update_log.txt
