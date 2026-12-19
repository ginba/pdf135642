@echo off
rem PDF 拼版 135642：安裝與執行（Windows）
rem 雙擊執行。第一次會建立虛擬環境並安裝套件，以後直接打開程式。
chcp 65001 >nul
setlocal
cd /d "%~dp0"

rem 找 3.11 以上的 Python：先用 py 啟動器，再試 python
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "PY=python"
if not defined PY goto :no_python

rem 套件還沒裝好就安裝（中途失敗的話，下次會重新安裝）
".venv\Scripts\python.exe" -c "import pymupdf, PyQt6" >nul 2>&1
if not errorlevel 1 goto :run
echo 第一次執行，正在安裝所需套件，請稍候……
%PY% -m venv .venv || goto :install_failed
".venv\Scripts\python.exe" -m pip install --upgrade pip || goto :install_failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :install_failed
echo 安裝完成。

:run
rem 用 pythonw 打開，不會多一個黑色視窗
start "" ".venv\Scripts\pythonw.exe" pdf135642.py
exit /b 0

:no_python
echo 需要 Python 3.11 以上。
echo 請到 https://www.python.org/downloads/ 下載安裝，
echo 安裝時請勾選「Add python.exe to PATH」，再雙擊本檔案。
echo.
pause
exit /b 1

:install_failed
echo.
echo 安裝失敗，請檢查網路連線後再試一次。
echo.
pause
exit /b 1
