@echo off
:: 以管理员权限运行Video2Obsidian
chcp 65001 >nul
title Video2Obsidian (管理员模式)

:: 请求管理员权限
>nul 2>&1 "%SYSTEMROOT%\system32\cacls.exe" "%SYSTEMROOT%\system32\config\system"
if '%errorlevel%' NEQ '0' (
    echo 请求管理员权限以注册全局热键Ctrl+Q...
    goto UACPrompt
) else ( goto gotAdmin )

:UACPrompt
    echo Set UAC = CreateObject^("Shell.Application"^) > "%temp%\getadmin.vbs"
    echo UAC.ShellExecute "%~s0", "", "", "runas", 1 >> "%temp%\getadmin.vbs"
    "%temp%\getadmin.vbs"
    exit /B

:gotAdmin
    if exist "%temp%\getadmin.vbs" ( del "%temp%\getadmin.vbs" )
    pushd "%CD%"
    CD /D "%~dp0"

echo ==========================================
echo   Video2Obsidian - 视频转Obsidian笔记
echo   管理员模式 - 全局热键Ctrl+Q可用
echo ==========================================
echo.

:: 设置CUDA库路径
set NVIDIA_BASE=c:\users\acer\appdata\roaming\trae solo cn\modulardata\ai-agent\vm\tools\python\Lib\site-packages\nvidia
set PATH=%NVIDIA_BASE%\cublas\bin;%NVIDIA_BASE%\cudnn\bin;%NVIDIA_BASE%\cuda_runtime\bin;%PATH%

:: 设置SSL跳过
set HF_HUB_DISABLE_SSL_VERIFY=1
set PYTHONHTTPSVERIFY=0

:: 运行程序
python "d:\traew bow\Video2Obsidian\video2obsidian.py"

if errorlevel 1 (
    echo.
    echo 程序异常退出，请检查错误信息
    pause
)
