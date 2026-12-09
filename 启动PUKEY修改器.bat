@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PYW="
for /f "delims=" %%I in ('where pyw 2^>nul') do (
    echo "%%I" | findstr /i /v "\\WindowsApps\\" >nul && if not defined PYW set "PYW=%%I"
)
if defined PYW (
    start "" "%PYW%" "%~dp0trainer_app.py"
    exit /b 0
)

for /f "delims=" %%I in ('where pythonw 2^>nul') do (
    echo "%%I" | findstr /i /v "\\WindowsApps\\" >nul && if not defined PYW set "PYW=%%I"
)
if defined PYW (
    start "" "%PYW%" "%~dp0trainer_app.py"
    exit /b 0
)

echo 未检测到可用的 Python 3.10+ 运行环境（pyw / pythonw）。
echo 请前往 https://www.python.org/downloads/ 安装 Python 3.10 或更高版本（需勾选 tcl/tk 与 py launcher）。
pause
exit /b 1
