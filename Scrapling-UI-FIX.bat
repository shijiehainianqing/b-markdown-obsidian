@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

title Scrapling UI Launcher

:: ========== 配置区 ==========
set "SCRIPT_NAME=scrapling_ui_launcher.py"
set "CANDIDATE_PATHS[0]=%~dp0%SCRIPT_NAME%"
set "CANDIDATE_PATHS[1]=%USERPROFILE%\Desktop\%SCRIPT_NAME%"
set "CANDIDATE_PATHS[2]=D:\Scrapling-UI-Desktop\%SCRIPT_NAME%"
set "CANDIDATE_PATHS[3]=%CD%\%SCRIPT_NAME%"

:: Python 候选路径
set "PYTHON_CANDIDATES[0]=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
set "PYTHON_CANDIDATES[1]=python"
set "PYTHON_CANDIDATES[2]=py -3"
set "PYTHON_CANDIDATES[3]=python3"
:: ============================

echo ========================================
echo    Scrapling UI - 多平台采集助手
echo ========================================
echo.

:: 查找启动脚本
set "SCRIPT_PATH="
for /L %%i in (0,1,3) do (
    if exist "!CANDIDATE_PATHS[%%i]!" (
        set "SCRIPT_PATH=!CANDIDATE_PATHS[%%i]!"
        goto :found_script
    )
)

:found_script
if not defined SCRIPT_PATH (
    echo [错误] 找不到 %SCRIPT_NAME%
    echo.
    echo 请确保以下位置之一存在该文件:
    for /L %%i in (0,1,3) do echo   - !CANDIDATE_PATHS[%%i]!
    echo.
    pause
    exit /b 1
)

echo [√] 找到启动脚本: !SCRIPT_PATH!

:: 查找 Python
set "PYTHON_EXE="
for /L %%i in (0,1,3) do (
    call :try_python "!PYTHON_CANDIDATES[%%i]!" PYTHON_EXE
    if defined PYTHON_EXE goto :found_python
)

:found_python
if not defined PYTHON_EXE (
    echo [错误] 找不到 Python，请先安装 Python 3.10+
    echo.
    pause
    exit /b 1
)

echo [√] 使用 Python: !PYTHON_EXE!
echo.
echo 正在启动服务...
echo.

:: 启动 Python 脚本
"!PYTHON_EXE!" "!SCRIPT_PATH!"
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if %EXIT_CODE% NEQ 0 (
    echo [警告] 程序异常退出，退出码: %EXIT_CODE%
)
echo 按任意键关闭窗口...
pause >nul
exit /b %EXIT_CODE%

:try_python
set "cmd=%~1"
%cmd% --version >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "%~2=%cmd%"
)
goto :eof
