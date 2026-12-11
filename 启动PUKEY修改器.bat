@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist "trainer_app.py" goto :NO_SCRIPT

set "PYEXE="
call :TRY_PY py
if defined PYEXE goto :LAUNCH
call :TRY_PY python
if defined PYEXE goto :LAUNCH

if exist "%LOCALAPPDATA%\Python\bin\python.exe" call :TRY_PY "%LOCALAPPDATA%\Python\bin\python.exe"
if defined PYEXE goto :LAUNCH

for /f "delims=" %%I in ('where py 2^>nul') do call :TRY_PY "%%I"
if defined PYEXE goto :LAUNCH

for /f "delims=" %%I in ('where python 2^>nul') do call :TRY_PY "%%I"
if defined PYEXE goto :LAUNCH

set "HAS_PY="
py --version >nul 2>&1 && set "HAS_PY=1"
if not defined HAS_PY python --version >nul 2>&1 && set "HAS_PY=1"
if defined HAS_PY goto :NO_TK

echo 未检测到可用的 Python 3.8+ 运行环境。
echo 请前往 https://www.python.org/downloads/windows/ 下载官方安装包，安装时勾选 Add python.exe to PATH。
echo 如果刚装完 Python，请关闭此窗口后重新双击启动。
echo.
pause
exit /b 1

:TRY_PY
if defined PYEXE exit /b 0
set "_PROBE=%TEMP%\pukey_py_probe_%RANDOM%.tmp"
"%~1" -c "import sys, tkinter; print(sys.executable)" >"%_PROBE%" 2>nul
if errorlevel 1 goto :TRY_PY_FAIL
set /p PYEXE=<"%_PROBE%"
del /q "%_PROBE%" >nul 2>&1
if defined PYEXE if not exist "%PYEXE%" set "PYEXE="
exit /b 0

:TRY_PY_FAIL
if exist "%_PROBE%" del /q "%_PROBE%" >nul 2>&1
exit /b 0

:LAUNCH
set "PYW=%PYEXE%"
for %%F in ("%PYEXE%") do if exist "%%~dpFpythonw.exe" set "PYW=%%~dpFpythonw.exe"
start "" "%PYW%" "trainer_app.py"
exit /b 0

:NO_SCRIPT
echo 找不到同目录下的 trainer_app.py。
echo 请先把下载的 ZIP 压缩包完整解压到普通文件夹，不要在压缩包预览窗口里直接双击启动！
echo.
pause
exit /b 1

:NO_TK
echo 检测到已安装 Python，但当前环境缺少图形界面组件 tkinter / tcl-tk。
echo 请重新运行 Python 官方安装包，选择 Modify 并勾选 tcl/tk and IDLE 后重试；
echo 也可以直接双击 trainer_app.py，或在当前目录打开 cmd 运行 python trainer_app.py 查看具体报错。
echo.
pause
exit /b 1
