@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

rem 这个 bat 放在哪里都能跑：先问系统星宝键道装在哪，再退回到 bat 自己所在目录。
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
echo 正在抓取最新汇率...
echo.

if exist "%RIME%\.venv\Scripts\python.exe" (
    "%RIME%\.venv\Scripts\python.exe" "%RIME%\tools\update_fx_rates.py"
) else (
    python "%RIME%\tools\update_fx_rates.py"
)

echo.
if errorlevel 1 (
    echo 抓取失败。可能是网络不通，或这台电脑没装 Python。
    echo 输入法会继续用上一份数据，不受影响。
) else (
    echo 已更新。回输入法直接打 =hl 就能看到新数据，不用重新部署。
)
echo.
pause