#!/bin/bash
# PDF 拼版 135642：安裝與執行（macOS）
# 雙擊執行。第一次會建立虛擬環境並安裝套件，以後直接打開程式。
set -e
cd "$(dirname "$0")"

pause_and_exit() {
    echo
    read -n 1 -s -r -p "按任意鍵關閉"
    exit 1
}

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
    pause_and_exit
fi

# 套件還沒裝好就安裝（中途失敗的話，下次會重新安裝）
if ! .venv/bin/python -c "import pymupdf, PyQt6" >/dev/null 2>&1; then
    echo "第一次執行，正在安裝所需套件，請稍候……"
    if ! { "$PY" -m venv .venv &&
           .venv/bin/python -m pip install --upgrade pip &&
           .venv/bin/python -m pip install -r requirements.txt; }; then
        echo
        echo "安裝失敗，請檢查網路連線後再試一次。"
        pause_and_exit
    fi
    echo "安裝完成。"
fi

echo "正在打開程式，使用期間請不要關閉這個視窗。"
.venv/bin/python pdf135642.py
