@echo off
setlocal
chcp 65001 > nul

:: 设置 PYTHONPATH 确保能找到项目模块和 lib
set PYTHONPATH=%PYTHONPATH%;%~dp0;%~dp0lib

cd /d "%~dp0"

echo --------------------------------------------------
echo           策略监控系统 启动中...
echo --------------------------------------------------
echo.

:: 运行数据更新脚本
python data/data_updater.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ❌ 数据更新过程中出现严重错误！
    echo 请检查上方控制台输出的错误信息。
    echo.
    pause
    exit /b
)

echo.
echo ✅ 数据更新完成！正在启动监控面板...
echo (提示：面板加载数据约需 3-5 秒，请耐心等待)
echo.

:: 启动监控面板，并告诉它跳过初始更新（因为刚才已经更新过了）
:: 先用 python 启动以便观察是否有错误输出
python utils/strategy_widget.py --skip-update

:: 检查是否成功启动
timeout /t 3 > nul
tasklist /fi "imagename eq python.exe" | findstr "python.exe" > nul
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ⚠️ 警告：监控面板可能启动失败。
    echo 如果没有看到面板出现，请查看 monitor_error.log 文件。
    echo.
    pause
) else (
    echo 🚀 监控面板已启动。
    timeout /t 2 > nul
)
pause
exit
