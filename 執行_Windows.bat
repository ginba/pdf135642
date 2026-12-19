@echo off
rem PDF 拼版 135642：執行（Windows）
rem 只負責打開程式，不會安裝或下載任何東西。
chcp 65001 >nul
setlocal
cd /d "%~dp0"

".venv\Scripts\python.exe" -c "import pymupdf, PyQt6" >nul 2>&1
if errorlevel 1 goto :not_installed

rem 用 pythonw 打開，不會多一個黑色視窗
start "" ".venv\Scripts\pythonw.exe" pdf135642.py
exit /b 0

:not_installed
echo 還沒有安裝，請先雙擊「安裝_Windows.bat」。
echo.
pause
exit /b 1
