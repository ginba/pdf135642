@echo off
rem PDF 拼版 135642：安裝（Windows）
rem 只需要雙擊一次。會在本資料夾建立 .venv 並下載所需套件，需要網路。
rem 已經安裝好的話，不會重複安裝。安裝好後，請用「執行_Windows.bat」打開程式。
chcp 65001 >nul
setlocal
cd /d "%~dp0"

".venv\Scripts\python.exe" -c "import pymupdf, PyQt6" >nul 2>&1
if not errorlevel 1 goto :already

rem 找 3.11 以上的 Python：先用 py 啟動器，再試 python
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "PY=python"
if not defined PY goto :no_python

echo 正在安裝所需套件，需要幾分鐘，請稍候……
%PY% -m venv .venv || goto :failed
".venv\Scripts\python.exe" -m pip install --upgrade pip || goto :failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :failed
".venv\Scripts\python.exe" -c "import pymupdf, PyQt6" || goto :failed
echo.
echo 安裝完成。請雙擊「執行_Windows.bat」打開程式。
goto :end

:already
echo 已經安裝好了，不需要再安裝。
echo 請雙擊「執行_Windows.bat」打開程式。
goto :end

:no_python
echo 需要 Python 3.11 以上。
echo 請到 https://www.python.org/downloads/ 下載安裝，
echo 安裝時請勾選「Add python.exe to PATH」，再雙擊本檔案。
goto :end

:failed
echo.
echo 安裝失敗，請檢查網路連線後，再雙擊本檔案。

:end
echo.
pause
