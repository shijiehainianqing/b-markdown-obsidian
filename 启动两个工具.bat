@echo off
chcp 65001 >nul
title Video2Obsidian + Clipboard 启动器

:: 设置CUDA路径
set NVIDIA_BASE=c:\users\acer\appdata\roaming\trae solo cn\modulardata\ai-agent\vm\tools\python\Lib\site-packages\nvidia
set PATH=%NVIDIA_BASE%\cublas\bin;%NVIDIA_BASE%\cudnn\bin;%NVIDIA_BASE%\cuda_runtime\bin;%PATH%
set HF_HUB_DISABLE_SSL_VERIFY=1
set PYTHONHTTPSVERIFY=0

echo 正在启动剪贴板历史工具...
start "ClipboardHistory" python -u "d:\traew bow\clipboard_history.py" --hidden

echo 正在启动Video2Obsidian...
start "Video2Obsidian" python -u "d:\traew bow\Video2Obsidian\video2obsidian.py" --hidden

echo.
echo 两个工具已启动:
echo   Ctrl+B - 剪贴板历史
echo   Ctrl+Q - Video2Obsidian
echo.
timeout /t 5 >nul
