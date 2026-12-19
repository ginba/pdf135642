#!/usr/bin/env python3
"""藏文長條頁 PDF 拼版工具：每六頁重排，每三頁由上到下拼成一張 A3 / B4 / A4（橫向）。

執行：uv run pdf135642.py（首次執行會自動建立虛擬環境並安裝套件）
"""
import os
import re
import sys
import tempfile
from pathlib import Path

import pymupdf
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QButtonGroup, QFileDialog, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QProgressBar, QPushButton, QRadioButton,
    QSizePolicy, QVBoxLayout, QWidget,
)

MM = 72 / 25.4  # 1 mm 等於多少 pt

# 成品尺寸（寬, 高）mm。每條高度 = 成品高 / 3：A3 99、B4 85.67（約 86）、A4 70
PAPERS = {"A3": (420, 297), "B4": (364, 257), "A4": (297, 210)}
ORDERS = {"135642": (1, 3, 5, 6, 4, 2), "123456": (1, 2, 3, 4, 5, 6)}

MARK_LENGTH = 10 * MM  # 裁切記號長 1 公分
MARK_WIDTH = 1         # 裁切記號粗 1 磅

# 本程式輸出的檔名結尾，處理資料夾時用來略過舊成品
OUTPUT_RE = re.compile(r"_(A3|B4|A4)_(135642|123456)$")


class Cancelled(Exception):
    pass


def page_sequence(count, order):
    """重排後的頁碼（從 0 起），None 代表補足用的空白頁。"""
    seq = []
    for start in range(0, count, 6):
        for k in ORDERS[order]:
            n = start + k - 1
            seq.append(n if n < count else None)
    return seq


def draw_cut_marks(sheet):
    """在三條之間的兩個拼接處，從紙的左右邊緣向內各畫一段裁切記號。"""
    width, height = sheet.rect.width, sheet.rect.height
    for y in (height / 3, height * 2 / 3):
        for x0, x1 in ((0, MARK_LENGTH), (width - MARK_LENGTH, width)):
            sheet.draw_line((x0, y), (x1, y), color=(0, 0, 0), width=MARK_WIDTH)


def impose(src_path, dst_path, paper, order, progress=lambda done, total: None):
    """處理一個 PDF。progress 可以拋出 Cancelled 來中止，此時不會留下半成品。"""
    width, height = (v * MM for v in PAPERS[paper])
    strip = height / 3
    tmp_path = None
    with pymupdf.open(src_path) as src, pymupdf.open() as out:
        if src.needs_pass:
            raise ValueError("文件有密碼保護，無法處理")
        if not len(src):
            raise ValueError("文件沒有頁面")
        if any(next(p.annots(), None) or next(p.widgets(), None) for p in src):
            src.bake()  # 把註解、表單內容固定到頁面上，否則拼版時會遺失

        seq = page_sequence(len(src), order)
        sheet = None
        for i, pno in enumerate(seq):
            if i % 3 == 0:
                sheet = out.new_page(width=width, height=height)
            if pno is not None:
                page = src[pno]
                rotation = page.rotation
                if rotation:
                    page.set_rotation(0)
                if page.get_contents():
                    top = (i % 3) * strip
                    # 等比例縮放、置中，不裁切
                    sheet.show_pdf_page(
                        pymupdf.Rect(0, top, width, top + strip),
                        src, pno, keep_proportion=True, rotate=-rotation)
            if i % 6 == 2:  # 奇數頁（正面）的三條都放好了，最後才畫以免被蓋住
                draw_cut_marks(sheet)
            progress(i + 1, len(seq))

        try:
            # 先寫暫存檔再改名，中途出錯也不會破壞已有的成品
            fd, tmp_path = tempfile.mkstemp(suffix=".tmp", dir=Path(dst_path).parent)
            os.close(fd)
            out.save(tmp_path, garbage=3, deflate=True)
            os.chmod(tmp_path, 0o644)
            os.replace(tmp_path, dst_path)
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.remove(tmp_path)


def find_pdfs(path):
    """輸入是文件就處理該文件；是資料夾就處理其中（不含子資料夾）的 PDF。"""
    path = Path(path)
    if path.is_file():
        return [path] if path.suffix.lower() == ".pdf" else []
    return sorted(
        p for p in path.iterdir()
        if p.is_file() and p.suffix.lower() == ".pdf"
        and not p.name.startswith(".") and not OUTPUT_RE.search(p.stem))


class Worker(QThread):
    progress = pyqtSignal(int, str)         # 百分比, 說明
    result = pyqtSignal(list, list, bool)   # 成功的輸出, 失敗說明, 是否中止

    def __init__(self, files, paper, order):
        super().__init__()
        self.files, self.paper, self.order = files, paper, order

    def run(self):
        done, errors = [], []
        total = len(self.files)
        for idx, src in enumerate(self.files):
            def report(page, pages):
                if self.isInterruptionRequested():
                    raise Cancelled
                self.progress.emit(
                    int((idx + page / pages) * 100 / total),
                    f"（{idx + 1}/{total}）{src.name}　第 {page}/{pages} 頁")

            dst = src.with_name(f"{src.stem}_{self.paper}_{self.order}.pdf")
            try:
                impose(src, dst, self.paper, self.order, report)
                done.append(str(dst))
            except Cancelled:
                self.result.emit(done, errors, True)
                return
            except Exception as e:  # 一個文件失敗不影響其他文件
                errors.append(f"{src.name}：{e}")
        self.result.emit(done, errors, False)


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.setWindowTitle("PDF 拼版 135642")
        self.setAcceptDrops(True)

        # 第一行：文檔或資料夾
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("選擇 PDF 或資料夾，也可以直接拖進視窗")
        self.path_edit.setAcceptDrops(False)  # 交給視窗處理拖放
        self.file_btn = QPushButton("文檔…")
        self.file_btn.clicked.connect(self.choose_file)
        self.dir_btn = QPushButton("資料夾…")
        self.dir_btn.clicked.connect(self.choose_dir)
        row1 = QHBoxLayout()
        row1.addWidget(self.path_edit, 1)
        row1.addWidget(self.file_btn)
        row1.addWidget(self.dir_btn)

        # 第二、三行：尺寸與順序
        row2, self.paper_group = self.radio_row(["A3", "B4", "A4"])
        row3, self.order_group = self.radio_row(["135642", "123456"])

        # 第四行：進度
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.status = QLabel("請選擇文檔或資料夾")
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(40)
        self.status.setAlignment(Qt.AlignmentFlag.AlignTop)
        row4 = QVBoxLayout()
        row4.addWidget(self.bar)
        row4.addWidget(self.status)

        # 右側大按鈕
        self.start_btn = self.big_button("開始", "#2e7d32", "#256628")
        self.start_btn.clicked.connect(self.start)
        self.close_btn = self.big_button("關閉", "#b23b3b", "#8f2f2f")
        self.close_btn.clicked.connect(self.close)
        right = QVBoxLayout()
        right.addWidget(self.start_btn, 3)
        right.addWidget(self.close_btn, 2)

        grid = QGridLayout(self)
        grid.setContentsMargins(20, 20, 20, 20)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(16)
        for r, (text, row) in enumerate(
                [("待處理", row1), ("尺寸", row2), ("順序", row3), ("進度", row4)]):
            grid.addWidget(QLabel(text), r, 0)
            grid.addLayout(row, r, 1)
        grid.addLayout(right, 0, 2, 4, 1)
        grid.setColumnStretch(1, 1)
        self.resize(780, 270)

    def radio_row(self, names):
        row, group = QHBoxLayout(), QButtonGroup(self)
        for name in names:
            btn = QRadioButton(name)
            group.addButton(btn)
            row.addWidget(btn)
            row.addSpacing(24)
        group.buttons()[0].setChecked(True)
        row.addStretch()
        return row, group

    @staticmethod
    def big_button(text, color, pressed):
        btn = QPushButton(text)
        btn.setMinimumWidth(150)
        btn.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        btn.setStyleSheet(
            f"QPushButton{{font-size:28px;font-weight:bold;color:white;"
            f"background:{color};border-radius:10px;}}"
            f"QPushButton:pressed{{background:{pressed};}}"
            f"QPushButton:disabled{{background:#9e9e9e;}}")
        return btn

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "選擇 PDF", self.path_edit.text(), "PDF (*.pdf *.PDF)")
        if path:
            self.path_edit.setText(path)

    def choose_dir(self):
        path = QFileDialog.getExistingDirectory(self, "選擇資料夾", self.path_edit.text())
        if path:
            self.path_edit.setText(path)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and not self.worker:
            event.acceptProposedAction()

    def dropEvent(self, event):
        path = event.mimeData().urls()[0].toLocalFile()
        if path:
            self.path_edit.setText(path)

    def set_busy(self, busy):
        for w in [self.path_edit, self.file_btn, self.dir_btn, self.start_btn,
                  *self.paper_group.buttons(), *self.order_group.buttons()]:
            w.setEnabled(not busy)

    def start(self):
        self.bar.setValue(0)
        text = self.path_edit.text().strip()
        if not text or not Path(text).exists():
            self.status.setText("找不到文檔或資料夾，請重新選擇")
            return
        try:
            files = find_pdfs(text)
        except OSError as e:
            self.status.setText(f"無法讀取資料夾：{e}")
            return
        if not files:
            self.status.setText("沒有可處理的 PDF")
            return
        self.set_busy(True)
        self.worker = Worker(files, self.paper_group.checkedButton().text(),
                             self.order_group.checkedButton().text())
        self.worker.progress.connect(self.on_progress)
        self.worker.result.connect(self.on_result)
        self.worker.start()

    def on_progress(self, percent, text):
        self.bar.setValue(percent)
        self.status.setText(text)

    def on_result(self, done, errors, cancelled):
        self.worker.wait()
        self.worker = None
        self.set_busy(False)
        if cancelled:
            self.status.setText("已中止")
            return
        self.bar.setValue(100)
        if len(done) == 1 and not errors:
            text = f"完成：{Path(done[0]).name}"
        else:
            text = f"完成 {len(done)} 個" + (f"，失敗 {len(errors)} 個" if errors else "")
        self.status.setText(text)
        if errors:
            QMessageBox.warning(self, "部分文檔未能處理", "\n".join(errors))

    def closeEvent(self, event):
        if self.worker:
            self.worker.requestInterruption()
            self.worker.wait()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
