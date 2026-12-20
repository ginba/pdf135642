# Tibetan Pecha PDF Imposition Tool: Duplex Printing without Acrobat Pro

[中文](README.md)

Combines the pages of a Tibetan Buddhist pecha (long, narrow loose-leaf text) for double-sided printing, and splits combined files back into single pages. No need for Adobe Acrobat Pro or an imposition plug-in. Works on Mac and Windows. (Program name: pdf135642)

Each page of a pecha is a long horizontal strip. This program reorders a PDF of strip pages in groups of six and stacks every three pages top to bottom on one landscape A3, B4 or A4 sheet. After printing double-sided and cutting along the crop marks, each strip carries two consecutive pages on its front and back.

The window has four tabs:

| Tab | What it does | Order options |
|-----|--------------|---------------|
| 三合一 (3 in 1) | Combines three pages on each sheet | `135642`, `123456` |
| 一分三 (1 into 3) | Splits a 3-in-1 file back into single pages | `135642`, `123456` |
| 二合一 (2 in 1) | Combines two pages on each sheet | `1342`, `1234` |
| 一分二 (1 into 2) | Splits a 2-in-1 file back into single pages | `1342`, `1234` |

**Interface language**: the menu at the top right of the window switches between 中文 (Chinese), English and བོད་ཡིག (Tibetan), and the program remembers your choice. On first launch it uses Chinese on a Chinese system and English otherwise. The Tibetan translation is a draft; corrections are welcome. All translations are in the `TEXTS` table near the top of `pdf135642.py`.

## 3 in 1

- **Two page orders**
  - `135642`: for double-sided printing. The front of the sheet holds pages 1, 3, 5 from top to bottom and the back holds pages 6, 4, 2. Printed double-sided with long-edge flip, the strips come out as 1/2, 3/4 and 5/6.
  - `123456`: keeps the original order, three pages per sheet.
- **Three paper sizes** (landscape)

  | Size | Sheet (mm) | Strip height (mm) |
  |------|------------|-------------------|
  | A3   | 420 × 297  | 99                |
  | B4   | 364 × 257  | about 86          |
  | A4   | 297 × 210  | 70                |

- **Crop marks**: on the front of each sheet, a 1 cm line on the left and right edges marks each boundary between strips. Cut between matching marks to get three strips.
- **Batch processing**: pick a single PDF or a folder (subfolders are not included), or drag a file or folder into the window.
- Blank pages are added at the end when the page count is not a multiple of six.
- Pages are scaled proportionally and centred, so nothing is cropped. Annotations and form fields are kept.
- The original file is never modified.

## 1 into 3

Use this to turn a printed (or scanned) 3-in-1 file back into one strip per page.

- Each page is turned to landscape (portrait pages are rotated 90° clockwise), then cut at one third and two thirds of its height.
- With `135642`, every six strips are reordered as 1, 6, 2, 5, 3, 4, which restores the original order 1, 2, 3, 4, 5, 6.
- With `123456`, the strips keep their order.
- **Blank pages**: all pages are kept by default. Tick 刪除最後的空白頁 (remove trailing blank pages) to drop the run of completely white pages at the end, such as the padding added when combining. Only completely white pages are recognised: the background tone or specks of a scan count as content, so those pages are kept; a blank page that was in the original document is removed too.

## 2 in 1

- Paper sizes: A3, B4, A4 (default A4), landscape.
- `1342`: in groups of four, the front of the sheet holds pages 1 and 3 from top to bottom and the back holds pages 4 and 2. Printed double-sided with long-edge flip, the two halves come out as 1/2 and 3/4.
- `1234`: keeps the original order, two pages per sheet.
- Each page is scaled proportionally into the top or bottom half. The front has crop marks at the middle, and blank pages are added when the last group has fewer than four pages.

## 1 into 2

- Each page is turned to landscape and cut horizontally into a top and a bottom page.
- With `1342`, every four pages are reordered as 1, 4, 2, 3, which restores the original order 1, 2, 3, 4.
- **Blank pages**: as in 1 into 3, kept by default, with an option to remove trailing blank pages.

## Installing and running

### Install and run files (macOS / Windows)

Installing and running are two separate files: install once, then open the program with the run file each time. The run file never installs or downloads anything.

| | Install (once) | Run (each time) |
|---|---|---|
| macOS | `安裝_Mac.command` | `執行_Mac.command` |
| Windows | `安裝_Windows.bat` | `執行_Windows.bat` |

1. Install Python 3.11 or later from [python.org](https://www.python.org/downloads/). On Windows, tick "Add python.exe to PATH" during installation.
2. Download this repository (see "If it won't open after downloading" below).
3. Double-click the install file (安裝 = install). It creates `.venv` in the folder and downloads the packages, so it needs an internet connection and takes a few minutes. If everything is already installed, it just says so and installs nothing.
4. Double-click the run file (執行 = run) to open the program. If nothing is installed yet, it only reminds you to install first. On macOS, keep the Terminal window open while you use the program.

To reinstall, delete the `.venv` folder and double-click the install file again.

### Run with uv (macOS / Windows)

1. Install [uv](https://docs.astral.sh/uv/):

   macOS:
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   Windows (PowerShell):
   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

2. Download this repository and, in its folder, run:
   ```bash
   uv run pdf135642.py
   ```
   The first run downloads Python and the required packages.

### Run with pip

Requires Python 3.11 or later:

```bash
python -m pip install -r requirements.txt
python pdf135642.py
```

On macOS, use `python3` instead of `python`.

### If it won't open after downloading

Files downloaded from the internet are marked as such by the system and may be blocked the first time you open them. This has nothing to do with what the files contain; it happens because the program is not signed and notarised by Apple or Microsoft.

Files downloaded with `git clone` are not marked; files from **Code → Download ZIP** on the GitHub page are.

**macOS**: if it says the developer cannot be verified, either:

- Click Done, open System Settings → Privacy & Security, scroll down to the blocked file and click Open Anyway. You only need to do this once per file.
- Or clear the mark from the whole folder in Terminal (replace the path with the folder you extracted):
  ```bash
  xattr -dr com.apple.quarantine ~/Downloads/pdf135642-main
  ```

**Windows**:

- Before extracting, right-click the ZIP file → Properties, tick Unblock and click OK; the extracted files will not be blocked.
- If you have already extracted it and see "Windows protected your PC", click More info → Run anyway.

## Usage

The interface is in Chinese:

1. Choose a tab.
2. **待處理** (input): choose a PDF or a folder, or drag one into the window.
3. **尺寸** (size, combining tabs only): choose A3, B4 or A4.
4. **順序** (order): choose the page order.
5. **空白頁** (blank pages, splitting tabs only): whether to remove trailing blank pages; off by default.
6. Click **開始** (Start).

The result is saved next to the original, and an existing file with the same name is overwritten:

| Tab | Example |
|-----|---------|
| 3 in 1 | `001.pdf` → `001_A3_135642.pdf` |
| 1 into 3 | `001_A3_135642.pdf` → `001_A3_135642_split3_135642.pdf` |
| 2 in 1 | `001.pdf` → `001_A4_1342.pdf` |
| 1 into 2 | `001_A4_1342.pdf` → `001_A4_1342_split2_1342.pdf` |

When processing a folder, files the same tab produced earlier are skipped.

### Double-sided printing

When printing a `135642` or `1342` result:

- Choose **double-sided, flip on long edge**
- Choose **actual size (100%)**, not fit to page
- Print one test sheet first to check that the front and back line up

## Troubleshooting

- **`uv` command not found**: close the terminal window and open it again.
- **`pdf135642.py` not found**: the terminal is not in the program's folder; `cd` into it first.
- **"文件有密碼保護" (the file is password-protected)**: remove the PDF's password first.

## Built with

- [PyMuPDF](https://pymupdf.readthedocs.io/): reading and writing PDFs
- [PyQt6](https://www.riverbankcomputing.com/software/pyqt/): user interface
