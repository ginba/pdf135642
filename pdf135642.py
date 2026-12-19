#!/usr/bin/env python3
"""藏文長條法本 PDF 拼版與分頁工具。

三合一：每六頁重排，每三頁由上到下拼成一張 A3 / B4 / A4（橫向），以便雙面列印。
一分三：把三合一的成品切回單條，並恢復原本頁序。
二合一：每四頁重排，每兩頁由上到下拼成一張橫向紙。
一分二：把二合一的成品切回單頁，並恢復原本頁序。

執行：uv run pdf135642.py（首次執行會自動建立虛擬環境並安裝套件）
"""
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QProgressBar, QPushButton, QRadioButton,
    QSizePolicy, QTabWidget, QVBoxLayout, QWidget,
)

MM = 72 / 25.4  # 1 mm 等於多少 pt

# 成品尺寸（寬, 高）mm，橫向
PAPERS = {"A3": (420, 297), "B4": (364, 257), "A4": (297, 210)}

MARK_LENGTH = 10 * MM  # 裁切記號長 1 公分
MARK_WIDTH = 1         # 裁切記號粗 1 磅


@dataclass(frozen=True)
class Mode:
    title: str            # 標籤名稱
    parts: int            # 一張紙由上到下分成幾份
    split: bool           # True 為分頁，False 為合併
    orders: dict          # 選項名稱 → 每組的頁序（從 1 起）
    default_paper: str = ""  # 合併才需要紙張尺寸

    def output_stem(self, stem, order, paper):
        if self.split:
            return f"{stem}_split{self.parts}_{order}"
        return f"{stem}_{paper}_{order}"

    def is_output(self, stem):
        """是不是本模式產生的成品；處理資料夾時用來略過。"""
        orders = "|".join(self.orders)
        if self.split:
            pattern = rf"_split{self.parts}_({orders})$"
        else:
            pattern = rf"_({'|'.join(PAPERS)})_({orders})$"
        return re.search(pattern, stem) is not None


# 合併的頁序決定每張紙上放哪幾頁：前半組是正面由上到下，後半組是背面由上到下。
# 長邊翻轉雙面列印後，每一條的正反面就是連續兩頁。
# 分頁的頁序是合併的反向：把紙面上由上到下、先正面後背面的各條，排回原本頁序。
MODES = [
    Mode("三合一", 3, False,
         {"135642": (1, 3, 5, 6, 4, 2), "123456": (1, 2, 3, 4, 5, 6)}, "A3"),
    Mode("一分三", 3, True,
         {"135642": (1, 6, 2, 5, 3, 4), "123456": (1, 2, 3, 4, 5, 6)}),
    Mode("二合一", 2, False,
         {"1342": (1, 3, 4, 2), "1234": (1, 2, 3, 4)}, "A4"),
    Mode("一分二", 2, True,
         {"1342": (1, 4, 2, 3), "1234": (1, 2, 3, 4)}),
]


class Cancelled(Exception):
    pass


def reorder(count, order):
    """按頁序每組重排，回傳從 0 起的位置；None 代表不足一組時補的空位。"""
    seq = []
    for start in range(0, count, len(order)):
        for k in order:
            n = start + k - 1
            seq.append(n if n < count else None)
    return seq


def draw_cut_marks(sheet, parts):
    """在各條之間的拼接處，從紙的左右邊緣向內各畫一段裁切記號。"""
    width, height = sheet.rect.width, sheet.rect.height
    for j in range(1, parts):
        y = height * j / parts
        for x0, x1 in ((0, MARK_LENGTH), (width - MARK_LENGTH, width)):
            sheet.draw_line((x0, y), (x1, y), color=(0, 0, 0), width=MARK_WIDTH)


def place(target, rect, src, pno, extra_rotate=0):
    """把 src 第 pno 頁照畫面上看到的方向放進 rect，等比例縮放、置中。

    extra_rotate 是再順時針轉的角度。空白頁沒有內容可放，直接略過。
    """
    page = src[pno]
    rotation = page.rotation
    if rotation:
        page.set_rotation(0)
    if page.get_contents():
        target.show_pdf_page(rect, src, pno, keep_proportion=True,
                             rotate=-rotation - extra_rotate)


def merge(src, out, mode, order, paper, progress):
    """合併：重排後每 parts 頁由上到下拼成一張橫向紙。"""
    width, height = (v * MM for v in PAPERS[paper])
    strip = height / mode.parts
    seq = reorder(len(src), mode.orders[order])
    sheet = None
    for i, pno in enumerate(seq):
        slot = i % mode.parts
        if slot == 0:
            sheet = out.new_page(width=width, height=height)
        if pno is not None:
            top = slot * strip
            place(sheet, pymupdf.Rect(0, top, width, top + strip), src, pno)
        if i % (2 * mode.parts) == mode.parts - 1:
            # 正面的各條都放好了，最後才畫裁切記號以免被蓋住
            draw_cut_marks(sheet, mode.parts)
        progress(i + 1, len(seq))


def strip_rect(page, j, parts):
    width, height = page.rect.width, page.rect.height
    return pymupdf.Rect(0, height * j / parts, width, height * (j + 1) / parts)


def strip_is_blank(page, j, parts):
    """這一條是不是空白。避開邊緣與裁切記號，只看中間的部分。"""
    if not page.get_contents():
        return True
    r = strip_rect(page, j, parts)
    margin = MARK_LENGTH + 2 * MM
    inner = pymupdf.Rect(r.x0 + margin, r.y0 + 2 * MM, r.x1 - margin, r.y1 - 2 * MM)
    pix = page.get_pixmap(clip=inner, dpi=36, colorspace=pymupdf.csGRAY)
    return not pix.samples or min(pix.samples) >= 250


def split(src, out, mode, order, progress, trim_blank=False):
    """分頁：頁面轉成橫向，由上到下切成 parts 條，再排回原本頁序。

    trim_blank 為 True 時，去掉最後連續的空白頁（例如合併時補上的）。
    """
    total = len(src) * (mode.parts + 1)
    done = 0
    with pymupdf.open() as flat:
        # 先把每頁轉成沒有旋轉設定的橫向頁面，之後才好按座標切割
        for pno in range(len(src)):
            rect = src[pno].rect  # 畫面上看到的大小，已計入旋轉設定
            w, h = rect.width, rect.height
            extra = 90 if w < h else 0  # 直向的頁面順時針轉成橫向
            if extra:
                w, h = h, w
            page = flat.new_page(width=w, height=h)
            place(page, page.rect, src, pno, extra)
            done += 1
            progress(done, total)

        strips = [(n, j) for n in range(len(flat)) for j in range(mode.parts)]
        seq = [k for k in reorder(len(strips), mode.orders[order]) if k is not None]
        while trim_blank and seq:
            n, j = strips[seq[-1]]
            if not strip_is_blank(flat[n], j, mode.parts):
                break
            seq.pop()
        if not seq:
            raise ValueError("文件沒有內容")

        total = done + len(seq)
        for k in seq:
            n, j = strips[k]
            clip = strip_rect(flat[n], j, mode.parts)
            page = out.new_page(width=clip.width, height=clip.height)
            if flat[n].get_contents():
                page.show_pdf_page(page.rect, flat, n, clip=clip)
            done += 1
            progress(done, total)


def process(src_path, dst_path, mode, order, paper="", trim_blank=False,
            progress=lambda done, total: None):
    """處理一個 PDF。progress 可以拋出 Cancelled 來中止，此時不會留下半成品。"""
    tmp_path = None
    with pymupdf.open(src_path) as src, pymupdf.open() as out:
        if src.needs_pass:
            raise ValueError("文件有密碼保護，無法處理")
        if not len(src):
            raise ValueError("文件沒有頁面")
        if any(next(p.annots(), None) or next(p.widgets(), None) for p in src):
            src.bake()  # 把註解、表單內容固定到頁面上，否則拼版時會遺失

        if mode.split:
            split(src, out, mode, order, progress, trim_blank)
        else:
            merge(src, out, mode, order, paper, progress)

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


def find_pdfs(path, mode):
    """輸入是文件就處理該文件；是資料夾就處理其中（不含子資料夾）的 PDF，
    略過本模式之前產生的成品。"""
    path = Path(path)
    if path.is_file():
        return [path] if path.suffix.lower() == ".pdf" else []
    return sorted(
        p for p in path.iterdir()
        if p.is_file() and p.suffix.lower() == ".pdf"
        and not p.name.startswith(".") and not mode.is_output(p.stem))


class Worker(QThread):
    progress = pyqtSignal(int, str)         # 百分比, 說明
    result = pyqtSignal(list, list, bool)   # 成功的輸出, 失敗說明, 是否中止

    def __init__(self, files, mode, order, paper, trim_blank):
        super().__init__()
        self.files, self.mode, self.order, self.paper = files, mode, order, paper
        self.trim_blank = trim_blank

    def run(self):
        done, errors = [], []
        total = len(self.files)
        for idx, src in enumerate(self.files):
            def report(step, steps):
                if self.isInterruptionRequested():
                    raise Cancelled
                self.progress.emit(
                    int((idx + step / steps) * 100 / total),
                    f"（{idx + 1}/{total}）{src.name}　{step}/{steps}")

            stem = self.mode.output_stem(src.stem, self.order, self.paper)
            dst = src.with_name(f"{stem}.pdf")
            try:
                process(src, dst, self.mode, self.order, self.paper,
                        self.trim_blank, report)
                done.append(str(dst))
            except Cancelled:
                self.result.emit(done, errors, True)
                return
            except Exception as e:  # 一個文件失敗不影響其他文件
                errors.append(f"{src.name}：{e}")
        self.result.emit(done, errors, False)


class Panel(QWidget):
    """一個標籤頁：待處理、（尺寸）、順序、進度。"""

    def __init__(self, mode):
        super().__init__()
        self.mode = mode

        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("選擇 PDF 或資料夾，也可以直接拖進視窗")
        self.path_edit.setAcceptDrops(False)  # 交給視窗處理拖放
        self.file_btn = QPushButton("文檔…")
        self.file_btn.clicked.connect(self.choose_file)
        self.dir_btn = QPushButton("資料夾…")
        self.dir_btn.clicked.connect(self.choose_dir)
        path_row = QHBoxLayout()
        path_row.addWidget(self.path_edit, 1)
        path_row.addWidget(self.file_btn)
        path_row.addWidget(self.dir_btn)

        rows = [("待處理", path_row)]
        self.paper_group = None
        if not mode.split:
            paper_row, self.paper_group = self.radio_row(list(PAPERS), mode.default_paper)
            rows.append(("尺寸", paper_row))
        order_row, self.order_group = self.radio_row(list(mode.orders))
        rows.append(("順序", order_row))
        self.trim_box = None
        if mode.split:
            self.trim_box = QCheckBox("刪除最後的空白頁")  # 預設不刪
            blank_row = QHBoxLayout()
            blank_row.addWidget(self.trim_box)
            blank_row.addStretch()
            rows.append(("空白頁", blank_row))

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.status = QLabel("請選擇文檔或資料夾")
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(40)
        self.status.setAlignment(Qt.AlignmentFlag.AlignTop)
        progress_box = QVBoxLayout()
        progress_box.addWidget(self.bar)
        progress_box.addWidget(self.status)
        rows.append(("進度", progress_box))

        grid = QGridLayout(self)
        grid.setContentsMargins(16, 16, 16, 16)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(16)
        for r, (text, row) in enumerate(rows):
            grid.addWidget(QLabel(text), r, 0)
            grid.addLayout(row, r, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(len(rows), 1)

    def radio_row(self, names, default=""):
        row, group = QHBoxLayout(), QButtonGroup(self)
        for name in names:
            btn = QRadioButton(name)
            btn.setChecked(name == default)
            group.addButton(btn)
            row.addWidget(btn)
            row.addSpacing(24)
        if not group.checkedButton():
            group.buttons()[0].setChecked(True)
        row.addStretch()
        return row, group

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "選擇 PDF", self.path_edit.text(), "PDF (*.pdf *.PDF)")
        if path:
            self.path_edit.setText(path)

    def choose_dir(self):
        path = QFileDialog.getExistingDirectory(self, "選擇資料夾", self.path_edit.text())
        if path:
            self.path_edit.setText(path)

    def set_busy(self, busy):
        buttons = self.order_group.buttons()
        if self.paper_group:
            buttons += self.paper_group.buttons()
        if self.trim_box:
            buttons.append(self.trim_box)
        for w in [self.path_edit, self.file_btn, self.dir_btn, *buttons]:
            w.setEnabled(not busy)

    def make_worker(self):
        """檢查輸入，回傳 Worker；有問題就顯示原因並回傳 None。"""
        self.bar.setValue(0)
        text = self.path_edit.text().strip()
        if not text or not Path(text).exists():
            self.status.setText("找不到文檔或資料夾，請重新選擇")
            return None
        try:
            files = find_pdfs(text, self.mode)
        except OSError as e:
            self.status.setText(f"無法讀取資料夾：{e}")
            return None
        if not files:
            self.status.setText("沒有可處理的 PDF")
            return None
        paper = self.paper_group.checkedButton().text() if self.paper_group else ""
        trim_blank = bool(self.trim_box and self.trim_box.isChecked())
        return Worker(files, self.mode, self.order_group.checkedButton().text(),
                      paper, trim_blank)

    def on_progress(self, percent, text):
        self.bar.setValue(percent)
        self.status.setText(text)

    def on_result(self, done, errors, cancelled):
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


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.setWindowTitle("PDF 拼版 135642")
        self.setAcceptDrops(True)

        self.tabs = QTabWidget()
        self.panels = [Panel(mode) for mode in MODES]
        for panel in self.panels:
            self.tabs.addTab(panel, panel.mode.title)

        # 右側大按鈕，作用於目前的標籤
        self.start_btn = self.big_button("開始", "#2e7d32", "#256628")
        self.start_btn.clicked.connect(self.start)
        self.close_btn = self.big_button("關閉", "#b23b3b", "#8f2f2f")
        self.close_btn.clicked.connect(self.close)
        right = QVBoxLayout()
        right.addWidget(self.start_btn, 3)
        right.addWidget(self.close_btn, 2)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)
        layout.addWidget(self.tabs, 1)
        layout.addLayout(right)
        self.resize(820, 330)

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

    def current(self):
        return self.tabs.currentWidget()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and not self.worker:
            event.acceptProposedAction()

    def dropEvent(self, event):
        path = event.mimeData().urls()[0].toLocalFile()
        if path:
            self.current().path_edit.setText(path)

    def set_busy(self, busy):
        self.current().set_busy(busy)
        self.tabs.tabBar().setEnabled(not busy)  # 處理中不能切換標籤
        self.start_btn.setEnabled(not busy)

    def start(self):
        panel = self.current()
        worker = panel.make_worker()
        if not worker:
            return
        self.worker = worker
        self.set_busy(True)
        worker.progress.connect(panel.on_progress)
        worker.result.connect(self.on_result)
        worker.start()

    def on_result(self, done, errors, cancelled):
        self.worker.wait()
        self.worker = None
        self.set_busy(False)
        self.current().on_result(done, errors, cancelled)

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
