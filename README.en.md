# PDF Imposition 135642

[中文](README.md)

Combines the pages of a Tibetan pecha (long, narrow loose-leaf text) for double-sided printing.

Each page of a pecha is a long horizontal strip. This program reorders a PDF of strip pages in groups of six and stacks every three pages top to bottom on one landscape A3, B4 or A4 sheet. After printing double-sided and cutting along the crop marks, each strip carries two consecutive pages on its front and back.

## Features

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

## Installing and running

### macOS standalone app

On Apple silicon Macs (M1 or later) with macOS 14.4 or later, the packaged `PDF135642.app` runs without installing anything. The packaged app is not stored in this repository; see [安裝說明.txt](安裝說明.txt) (Chinese) for details.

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
   The first run downloads Python and the required packages. On macOS you can also double-click `執行_結合分頁_命令.command`.

### Run with pip

Requires Python 3.11 or later:

```bash
python -m pip install -r requirements.txt
python pdf135642.py
```

On macOS, use `python3` instead of `python`.

## Usage

The interface is in Chinese:

1. **待處理** (input): choose a PDF or a folder, or drag one into the window.
2. **尺寸** (size): choose A3, B4 or A4.
3. **順序** (order): choose `135642` (for double-sided printing and cutting) or `123456` (original order).
4. Click **開始** (Start).

The result is saved next to the original; for example `001.pdf` produces `001_A3_135642.pdf`. An existing file with the same name is overwritten. When processing a folder, files this program produced earlier are skipped.

### Double-sided printing

When printing a `135642` result:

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
