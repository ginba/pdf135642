#!/bin/bash
# PDF 拼版 135642：執行（macOS）
# 只負責打開程式，不會安裝或下載任何東西。
cd "$(dirname "$0")"

if ! .venv/bin/python -c "import pymupdf, PyQt6" >/dev/null 2>&1; then
    echo "還沒有安裝，請先雙擊「安裝_Mac.command」。"
    echo
    read -n 1 -s -r -p "按任意鍵關閉"
    echo
    exit 1
fi

echo "正在打開程式，使用期間請不要關閉這個視窗。"
exec .venv/bin/python pdf135642.py
