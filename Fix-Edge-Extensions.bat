@echo off
title Edge 扩展安装修复工具
echo ==============================
echo Edge 扩展安装问题修复工具
echo ==============================
echo.

:: 检查管理员权限
net session >nul 2>&1
if %errorLevel% NEQ 0 (
    echo [错误] 请右键此文件，选择"以管理员身份运行"！
    echo.
    pause
    exit /b 1
)

echo [1/5] 正在启动 BITS 服务...
net start BITS >nul 2>&1
sc config BITS start= demand >nul 2>&1
echo BITS 服务已启动
echo.

echo [2/5] 正在结束 Edge 进程...
taskkill /F /IM msedge.exe >nul 2>&1
timeout /t 2 /nobreak >nul
echo Edge 进程已结束
echo.

echo [3/5] 正在清理临时下载文件...
del /F /Q "%TEMP%\msedgecrxedge_*" >nul 2>&1
del /F /Q "%TEMP%\msedge_url_fetcher_*" >nul 2>&1
echo 临时文件已清理
echo.

echo [4/5] 正在清理 BITS 队列中卡住的 Edge 任务...
powershell -Command "Get-BitsTransfer -AllUsers -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -like '*edge*' -or $_.DisplayName -like '*msedge*' } | Remove-BitsTransfer -ErrorAction SilentlyContinue" >nul 2>&1
echo BITS 队列已清理
echo.

echo [5/5] 正在打开 Edge 修复界面...
echo.
echo 即将打开 Windows 设置中的 Edge 修复界面
echo 请点击"修改" -^> "修复"，等待修复完成后重启电脑
echo.
start ms-settings:installed-apps
echo.
echo ==============================
echo 修复步骤已完成！
echo ==============================
echo.
echo 接下来请：
echo 1. 在打开的设置页面中找到 Microsoft Edge
echo 2. 点击三个点 -^> 修改
echo 3. 选择"修复"（不要选"重置"）
echo 4. 修复完成后重启电脑
echo 5. 重启后再尝试安装扩展
echo.
pause
