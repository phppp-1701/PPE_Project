@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================================
echo   KHỞI ĐỘNG BRIDGE CAMERA FOFU (HTTP://127.0.0.1:8077)
echo ========================================================
echo.
python scripts\fofu_bridge.py --port 8077
pause
