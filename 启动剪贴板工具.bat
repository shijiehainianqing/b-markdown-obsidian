@echo off
chcp 65001 >nul
title 📋 剪贴板历史记录工具
echo ============================================================
echo    📋 剪贴板历史记录工具 - 桌面窗口版
echo ============================================================
echo.

:: 优先查找用户本地安装的Python
set "PYTHONW="
for %%v in (314 313 312 311 310) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%v\pythonw.exe" (
        set "PYTHONW=%LOCALAPPDATA%\Programs\Python\Python%%v\pythonw.exe"
        goto :found_python
    )
)
for %%v in (314 313 312 311 310) do (
    if exist "C:\Python%%v\pythonw.exe" (
        set "PYTHONW=C:\Python%%v\pythonw.exe"
        goto :found_python
    )
)

:: 检查PATH中的python
where pythonw >nul 2>nul
if %errorlevel% == 0 set "PYTHONW=pythonw"

:found_python
if "%PYTHONW%"=="" (
    echo [错误] 未检测到Python，请先安装Python 3.7+
    echo 下载地址: https://www.python.org/downloads/
    echo 安装时请务必勾选 "Add Python to PATH"
    echo.
    pause
    exit /b 1
)

echo [1/2] 检查并安装依赖库...
"%PYTHONW%" -m pip install pywin32 keyboard PyQt6 --break-system-packages -q 2>nul
echo       ✅ 依赖检查完成

echo.
echo [2/2] 正在启动剪贴板工具...
echo.
echo ============================================================
echo  ✅  剪贴板历史记录工具已启动！
echo ============================================================
echo.
echo  📝 使用说明:
echo  ─────────────────────────────────────────────────────────
echo   • 按 Ctrl+B     调出/隐藏历史记录窗口
echo   • 点击历史项    一键复制到剪贴板
echo   • 双击项目      固定/取消固定常用内容
echo   • 拖动窗口边缘  自由调整窗口大小
echo   • Esc键         隐藏窗口
echo.
echo  🟢 已设置开机自启动 - 开机后后台运行，直接按Ctrl+B使用
echo ============================================================
echo.

:: 使用pythonw启动（无黑框）
start "" "%PYTHONW%" "%~dp0clipboard_history.py"

timeout /t 2 /nobreak >nul
exit
