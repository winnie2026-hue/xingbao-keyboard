@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

rem 双击即把当前源码同步到 GitHub。放在哪里都能跑：先问系统装在哪，再退回 bat 自己所在目录。
set "RIME="
for /f "tokens=2,*" %%a in ('reg query "HKCU\Software\Rime\Weasel" /v RimeUserDir 2^>nul ^| findstr /i RimeUserDir') do set "RIME=%%b"

if not defined RIME if exist "%~dp0..\xingbao.schema.yaml" set "RIME=%~dp0.."
if not defined RIME if exist "%~dp0xingbao.schema.yaml" set "RIME=%~dp0"
if not defined RIME if exist "D:\Rime\xingbao.schema.yaml" set "RIME=D:\Rime"

if not defined RIME (
    echo 没找到星宝键道的安装目录。
    echo 请把本文件放回 星宝键道\tools 里再运行。
    echo.
    pause
    exit /b 1
)

echo 项目目录：%RIME%
echo.

if exist "%RIME%\.venv\Scripts\python.exe" (
    "%RIME%\.venv\Scripts\python.exe" "%RIME%\tools\push_github.py" %*
) else (
    python "%RIME%\tools\push_github.py" %*
)

echo.
if errorlevel 1 (
    echo 没能推上去，看上面的提示处理。
) else (
    echo 已同步到 GitHub。
)
echo.
pause
