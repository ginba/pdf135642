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
from PyQt6.QtCore import QLocale, QSettings, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QProgressBar, QPushButton, QRadioButton,
    QSizePolicy, QTabWidget, QVBoxLayout, QWidget,
)

MM = 72 / 25.4  # 1 mm 等於多少 pt

# 成品尺寸（寬, 高）mm，橫向
PAPERS = {"A3": (420, 297), "B4": (364, 257), "A4": (297, 210)}

MARK_LENGTH = 10 * MM  # 裁切記號長 1 公分
MARK_WIDTH = 1         # 裁切記號粗 1 磅


# ── 介面文字 ──────────────────────────────────────────────
# 程式裡用中文原句當作代號，這裡列出英文和藏文的對應。
# 要修改翻譯，只要改這張表；{name} 這類大括號是會被換掉的內容，請保留。
# 藏文是初稿，請熟悉藏文的人校對。
LANGUAGES = {"zh": "中文", "en": "English", "bo": "བོད་ཡིག"}  # 選單上用各自的文字

TEXTS = {
    "PDF 拼版 135642": {
        "en": "Pecha PDF Imposition 135642",
        "bo": "དཔེ་ཆའི་ PDF སྒྲིག་ཆས། 135642",
    },
    # 標籤
    "三合一": {"en": "3 in 1", "bo": "གསུམ་གཅིག་ཏུ་སྒྲིལ།"},
    "一分三": {"en": "1 into 3", "bo": "གཅིག་གསུམ་དུ་འབྱེད།"},
    "二合一": {"en": "2 in 1", "bo": "གཉིས་གཅིག་ཏུ་སྒྲིལ།"},
    "一分二": {"en": "1 into 2", "bo": "གཅིག་གཉིས་སུ་འབྱེད།"},
    # 左邊的欄位名稱
    "待處理": {"en": "Input", "bo": "ཡིག་ཆ།"},
    "尺寸": {"en": "Size", "bo": "ཤོག་ཚད།"},
    "順序": {"en": "Order", "bo": "གོ་རིམ།"},
    "空白頁": {"en": "Blank pages", "bo": "ཤོག་ངོས་སྟོང་པ།"},
    "進度": {"en": "Progress", "bo": "ཡར་ཐོན།"},
    # 按鈕與選項
    "文檔…": {"en": "File…", "bo": "ཡིག་ཆ…"},
    "資料夾…": {"en": "Folder…", "bo": "ཡིག་སྣོད…"},
    "開始": {"en": "Start", "bo": "འགོ་འཛུགས།"},
    "關閉": {"en": "Close", "bo": "སྒོ་རྒྱག"},
    "刪除最後的空白頁": {
        "en": "Delete blank pages at the end",
        "bo": "མཇུག་གི་ཤོག་ངོས་སྟོང་པ་སུབ།",
    },
    "選擇 PDF 或資料夾，也可以直接拖進視窗": {
        "en": "Choose a PDF or a folder, or drag it into the window",
        "bo": "PDF ཡང་ན་ཡིག་སྣོད་གདམ་པ། ཡང་ན་སྒེའུ་ཁུང་ནང་དུ་འདྲུད།",
    },
    "選擇 PDF": {"en": "Choose a PDF", "bo": "PDF གདམ་པ།"},
    "選擇資料夾": {"en": "Choose a folder", "bo": "ཡིག་སྣོད་གདམ་པ།"},
    # 狀態與訊息
    "請選擇文檔或資料夾": {
        "en": "Choose a file or a folder",
        "bo": "ཡིག་ཆ་ཡང་ན་ཡིག་སྣོད་གདམ་རོགས།",
    },
    "找不到文檔或資料夾，請重新選擇": {
        "en": "File or folder not found. Please choose again.",
        "bo": "ཡིག་ཆ་ཡང་ན་ཡིག་སྣོད་རྙེད་མ་སོང་། ཡང་བསྐྱར་གདམ་རོགས།",
    },
    "無法讀取資料夾：{error}": {
        "en": "Cannot read the folder: {error}",
        "bo": "ཡིག་སྣོད་ཀློག་མ་ཐུབ། {error}",
    },
    "沒有可處理的 PDF": {"en": "No PDF to process", "bo": "བཟོ་རྒྱུའི་ PDF མེད།"},
    "已中止": {"en": "Stopped", "bo": "མཚམས་བཞག་ཟིན།"},
    "完成：{name}": {"en": "Done: {name}", "bo": "ལེགས་གྲུབ། {name}"},
    "完成 {count} 個": {"en": "Done: {count}", "bo": "ལེགས་གྲུབ། {count}"},
    "完成 {done} 個，失敗 {failed} 個": {
        "en": "Done: {done}, failed: {failed}",
        "bo": "ལེགས་གྲུབ། {done} མ་འགྲུབ། {failed}",
    },
    "部分文檔未能處理": {
        "en": "Some files could not be processed",
        "bo": "ཡིག་ཆ་ཁ་ཤས་བཟོ་མ་ཐུབ།",
    },
    "文件有密碼保護，無法處理": {
        "en": "The file is password-protected",
        "bo": "ཡིག་ཆ་འདིར་གསང་གྲངས་ཡོད་པས་བཟོ་མི་ཐུབ།",
    },
    "文件沒有頁面": {"en": "The file has no pages", "bo": "ཡིག་ཆ་འདིར་ཤོག་ངོས་མེད།"},
    "文件沒有內容": {"en": "The file has no content", "bo": "ཡིག་ཆ་འདིར་ནང་དོན་མེད།"},
}

lang = "zh"  # 目前的介面語言，由 set_language 設定

# 藏文字型與放大倍數。Windows 內建的 Microsoft Himalaya 字很小，要放大較多。
if sys.platform == "win32":
    TIBETAN_FONT = ("Microsoft Himalaya", 1.6)
elif sys.platform == "darwin":
    TIBETAN_FONT = ("Kailasa", 1.2)
else:
    TIBETAN_FONT = ("Noto Serif Tibetan", 1.2)


def settings():
    return QSettings("pdf135642", "pdf135642")


def saved_language():
    """上次選的語言；第一次打開時看系統語言，中文系統用中文，其他用英文。"""
    code = settings().value("language", "")
    if code in LANGUAGES:
        return code
    system = QLocale.system().name()
    return "zh" if system.startswith("zh") else "bo" if system.startswith("bo") else "en"


def set_language(code, default_font):
    """切換介面語言；藏文時換成藏文字型並放大。"""
    global lang
    lang = code
    font = QFont(default_font)
    if code == "bo":
        family, scale = TIBETAN_FONT
        # 拉丁字母和數字仍用原本的字型，藏文字才用藏文字型
        font.setFamilies([default_font.family(), family])
        font.setPointSizeF(default_font.pointSizeF() * scale)
    QApplication.setFont(font)


def tr(text, **values):
    """把中文原句換成目前語言的文字，再填入大括號裡的內容。"""
    if lang != "zh":
        text = TEXTS.get(text, {}).get(lang, text)
    return text.format(**values) if values else text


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
            raise ValueError(tr("文件沒有內容"))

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
            raise ValueError(tr("文件有密碼保護，無法處理"))
        if not len(src):
            raise ValueError(tr("文件沒有頁面"))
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
        self.path_edit.setAcceptDrops(False)  # 交給視窗處理拖放
        self.file_btn = QPushButton()
        self.file_btn.clicked.connect(self.choose_file)
        self.dir_btn = QPushButton()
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
            self.trim_box = QCheckBox()  # 預設不刪
            blank_row = QHBoxLayout()
            blank_row.addWidget(self.trim_box)
            blank_row.addStretch()
            rows.append(("空白頁", blank_row))

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.status = QLabel()
        self.message = ("請選擇文檔或資料夾", {})  # 狀態列的原句，切換語言時重新翻譯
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
        self.row_labels = []
        for r, (text, row) in enumerate(rows):
            label = QLabel()
            self.row_labels.append((label, text))
            grid.addWidget(label, r, 0)
            grid.addLayout(row, r, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(len(rows), 1)
        self.retranslate()

    def retranslate(self):
        """按目前的語言重新設定這一頁的文字。"""
        self.path_edit.setPlaceholderText(tr("選擇 PDF 或資料夾，也可以直接拖進視窗"))
        self.file_btn.setText(tr("文檔…"))
        self.dir_btn.setText(tr("資料夾…"))
        if self.trim_box:
            self.trim_box.setText(tr("刪除最後的空白頁"))
        for label, text in self.row_labels:
            label.setText(tr(text))
        if self.message:
            self.status.setText(tr(self.message[0], **self.message[1]))

    def show_message(self, text, **values):
        """在狀態列顯示一句會跟著語言切換的話。"""
        self.message = (text, values)
        self.status.setText(tr(text, **values))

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
            self, tr("選擇 PDF"), self.path_edit.text(), "PDF (*.pdf *.PDF)")
        if path:
            self.path_edit.setText(path)

    def choose_dir(self):
        path = QFileDialog.getExistingDirectory(self, tr("選擇資料夾"), self.path_edit.text())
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
            self.show_message("找不到文檔或資料夾，請重新選擇")
            return None
        try:
            files = find_pdfs(text, self.mode)
        except OSError as e:
            self.show_message("無法讀取資料夾：{error}", error=e)
            return None
        if not files:
            self.show_message("沒有可處理的 PDF")
            return None
        paper = self.paper_group.checkedButton().text() if self.paper_group else ""
        trim_blank = bool(self.trim_box and self.trim_box.isChecked())
        return Worker(files, self.mode, self.order_group.checkedButton().text(),
                      paper, trim_blank)

    def on_progress(self, percent, text):
        self.bar.setValue(percent)
        self.message = None  # 進度只有檔名和數字，不必翻譯
        self.status.setText(text)

    def on_result(self, done, errors, cancelled):
        if cancelled:
            self.show_message("已中止")
            return
        self.bar.setValue(100)
        if len(done) == 1 and not errors:
            self.show_message("完成：{name}", name=Path(done[0]).name)
        elif errors:
            self.show_message("完成 {done} 個，失敗 {failed} 個",
                              done=len(done), failed=len(errors))
        else:
            self.show_message("完成 {count} 個", count=len(done))
        if errors:
            QMessageBox.warning(self, tr("部分文檔未能處理"), "\n".join(errors))


class MainWindow(QWidget):
    def __init__(self, default_font):
        super().__init__()
        self.worker = None
        self.default_font = default_font  # 切換語言前的系統字型
        self.setAcceptDrops(True)

        self.tabs = QTabWidget()
        self.panels = [Panel(mode) for mode in MODES]
        for panel in self.panels:
            self.tabs.addTab(panel, "")

        # 右上角的語言選單，每個語言用自己的文字顯示
        self.lang_box = QComboBox()
        for code, name in LANGUAGES.items():
            self.lang_box.addItem(name, code)
        self.lang_box.setCurrentIndex(list(LANGUAGES).index(lang))
        self.lang_box.currentIndexChanged.connect(self.change_language)

        # 右側大按鈕，作用於目前的標籤
        self.start_btn = self.big_button("", "#2e7d32", "#256628")
        self.start_btn.clicked.connect(self.start)
        self.close_btn = self.big_button("", "#b23b3b", "#8f2f2f")
        self.close_btn.clicked.connect(self.close)
        right = QVBoxLayout()
        right.addWidget(self.lang_box)
        right.addWidget(self.start_btn, 3)
        right.addWidget(self.close_btn, 2)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)
        layout.addWidget(self.tabs, 1)
        layout.addLayout(right)
        self.retranslate()
        self.resize(820, 330)

    def retranslate(self):
        self.setWindowTitle(tr("PDF 拼版 135642"))
        for i, panel in enumerate(self.panels):
            self.tabs.setTabText(i, tr(panel.mode.title))
            panel.retranslate()
        self.start_btn.setText(tr("開始"))
        self.close_btn.setText(tr("關閉"))

    def change_language(self):
        code = self.lang_box.currentData()
        set_language(code, self.default_font)
        settings().setValue("language", code)
        self.retranslate()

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
    default_font = app.font()
    set_language(saved_language(), default_font)
    window = MainWindow(default_font)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
