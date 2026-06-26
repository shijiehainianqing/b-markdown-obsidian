@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ========================================
echo    Scrapling UI 优化部署脚本
echo ========================================
echo.

set "WORKDIR=%~dp0"
set "PROJECTDIR=D:\Scrapling-UI-Desktop"
set "DESKTOP=%USERPROFILE%\Desktop"
set "TIMESTAMP=%date:~0,4%%date:~5,2%%date:~8,2%_%time:~0,2%%time:~3,2%%time:~6,2%"
set "TIMESTAMP=%TIMESTAMP: =0%"

echo [1/5] 备份原文件...
set "BACKUPDIR=%PROJECTDIR%\backup_%TIMESTAMP%"
mkdir "%BACKUPDIR%" 2>nul

if exist "%DESKTOP%\Scrapling-UI-FIX.bat" copy /Y "%DESKTOP%\Scrapling-UI-FIX.bat" "%BACKUPDIR%\Scrapling-UI-FIX.bat.bak" >nul
if exist "%DESKTOP%\scrapling_ui_launcher.py" copy /Y "%DESKTOP%\scrapling_ui_launcher.py" "%BACKUPDIR%\scrapling_ui_launcher.py.bak" >nul
if exist "%PROJECTDIR%\web-ui\backend\main.py" copy /Y "%PROJECTDIR%\web-ui\backend\main.py" "%BACKUPDIR%\main.py.bak" >nul
if exist "%PROJECTDIR%\web-ui\frontend\src\App.jsx" copy /Y "%PROJECTDIR%\web-ui\frontend\src\App.jsx" "%BACKUPDIR%\App.jsx.bak" >nul
echo 备份目录: %BACKUPDIR%
echo.

echo [2/5] 复制文件到桌面...
copy /Y "%WORKDIR%Scrapling-UI-FIX.bat" "%DESKTOP%\Scrapling-UI-FIX.bat" >nul
copy /Y "%WORKDIR%scrapling_ui_launcher.py" "%DESKTOP%\scrapling_ui_launcher.py" >nul
echo   [OK] Scrapling-UI-FIX.bat
echo   [OK] scrapling_ui_launcher.py
echo.

echo [3/5] 复制后端文件...
copy /Y "%WORKDIR%main_optimized.py" "%PROJECTDIR%\web-ui\backend\main.py" >nul
echo   [OK] web-ui\backend\main.py
echo.

echo [4/5] 复制前端文件和 .gitignore...
copy /Y "%WORKDIR%App_optimized.jsx" "%PROJECTDIR%\web-ui\frontend\src\App.jsx" >nul
echo   [OK] web-ui\frontend\src\App.jsx
if not exist "%PROJECTDIR%\.gitignore" (
    copy /Y "%WORKDIR%.gitignore" "%PROJECTDIR%\.gitignore" >nul
    echo   [OK] .gitignore (新增)
) else (
    echo   [SKIP] .gitignore 已存在
)
echo.

echo [5/5] 清理 Python 缓存...
for /d /r "%PROJECTDIR%" %%d in (__pycache__) do @if exist "%%d" rd /s /q "%%d"
echo   [OK] 已清理 __pycache__
echo.

echo ========================================
echo    基础文件替换完成！
echo ========================================
echo.
echo 重要：前端代码已修改，需要重新构建才能生效。
echo.

cd /d "%PROJECTDIR%\web-ui\frontend"
where npm >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo 正在构建前端 (npm run build)...
    echo.
    call npm run build
    if %ERRORLEVEL% EQU 0 (
        echo.
        echo   [OK] 前端构建成功！
    ) else (
        echo.
        echo   [警告] 前端构建失败，请手动运行 npm run build
    )
) else (
    echo   [警告] 未找到 npm，请手动在 frontend 目录运行: npm run build
)

echo.
echo ========================================
echo    部署完成！
echo ========================================
echo.
echo 备份位置: %BACKUPDIR%
echo.
echo 现在可以双击桌面的 Scrapling-UI-FIX.bat 启动！
echo.
pause
