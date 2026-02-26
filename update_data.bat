@echo off
chcp 65001
echo ==========================================
echo      动量轮动策略 - 数据自动更新脚本
echo ==========================================

cd /d "%~dp0"

echo 1. 正在检查并安装依赖库 (akshare, openpyxl)...
pip install -r requirements.txt

echo.
echo 2. 开始执行数据更新...
python data/data_updater.py

echo.
echo 3. 正在检查策略状态并发送桌面通知...
python utils/strategy_notifier.py

echo.
echo ==========================================
echo 更新与提醒完成！
echo ==========================================
pause
