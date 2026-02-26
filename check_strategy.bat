@echo off
chcp 65001
echo ==========================================
echo      动量轮动策略 - 状态检查与提醒
echo ==========================================

cd /d "%~dp0"

:: 检查是否需要更新数据 (可选，这里建议先更新再提醒)
:: call update_data.bat

echo 正在计算最新策略状态并发送通知...
python utils/strategy_notifier.py

echo.
echo 提醒已发送，请查看桌面右下角通知。
timeout /t 5
