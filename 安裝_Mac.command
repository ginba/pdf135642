#!/bin/bash
# PDF 拼版 135642：安裝（macOS）
# 只需要雙擊一次。會在本資料夾建立 .venv 並下載所需套件，需要網路。
# 已經安裝好的話，不會重複安裝。安裝好後，請用「執行_Mac.command」打開程式。
cd "$(dirname "$0")"

finish() {
    echo
    read -n 1 -s -r -p "按任意鍵關閉"
    echo
    exit "$1"
}

if .venv/bin/python -c "import pymupdf, PyQt6" >/dev/null 2>&1; then
    echo "已經安裝好了，不需要再安裝。"
    echo "請雙擊「執行_Mac.command」打開程式。"
    finish 0
fi

# 找 3.11 以上的 Python
PY=""
for cmd in python3.14 python3.13 python3.12 python3.11 python3; do
    if command -v "$cmd" >/dev/null 2>&1 &&
       "$cmd" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
        PY="$cmd"
        break
    fi
done
if [ -z "$PY" ]; then
    echo "需要 Python 3.11 以上。"
    echo "請到 https://www.python.org/downloads/ 下載安裝，再雙擊本檔案。"
    finish 1
fi

echo "正在安裝所需套件，需要幾分鐘，請稍候……"
if "$PY" -m venv .venv &&
   .venv/bin/python -m pip install --upgrade pip &&
   .venv/bin/python -m pip install -r requirements.txt &&
   .venv/bin/python -c "import pymupdf, PyQt6"; then
    echo
    echo "安裝完成。請雙擊「執行_Mac.command」打開程式。"
    finish 0
fi
echo
echo "安裝失敗，請檢查網路連線後，再雙擊本檔案。"
finish 1
