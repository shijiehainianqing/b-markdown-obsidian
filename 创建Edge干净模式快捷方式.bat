@echo off
title 创建 Edge 干净模式快捷方式
echo 正在创建 Edge 干净模式快捷方式...
echo.

set "TARGET=C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if not exist "%TARGET%" set "TARGET=C:\Program Files\Microsoft\Edge\Application\msedge.exe"

set "SHORTCUT_PATH=%USERPROFILE%\Desktop\Edge 干净模式.lnk"
set "ARGUMENTS=--user-data-dir=%USERPROFILE%\Edge-Clean-Profile"

echo 目标: %TARGET%
echo 参数: %ARGUMENTS%
echo 快捷方式位置: %SHORTCUT_PATH%
echo.

powershell -Command "$WshShell = New-Object -comObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%SHORTCUT_PATH%'); $Shortcut.TargetPath = '%TARGET%'; $Shortcut.Arguments = '%ARGUMENTS%'; $Shortcut.Save()"

if exist "%SHORTCUT_PATH%" (
    echo ✅ 快捷方式创建成功！
    echo.
    echo 桌面上现在有一个 "Edge 干净模式" 的快捷方式
    echo 用它打开 Edge 就是全新配置，可以正常安装扩展
    echo.
    echo 注意：这是独立的配置，和你原来的 Edge 数据不互通
    echo 你可以登录微软账户同步收藏夹和密码
) else (
    echo ❌ 创建失败
)

echo.
pause
