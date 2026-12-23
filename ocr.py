"""Turn scanned PDFs into text. Only needed for new files.

    pip install pytesseract PyMuPDF pillow
    python ocr.py folder_of_pdfs ocr_data_output

Tesseract itself must be installed too. W12345.pdf becomes W12345_ocr.txt.
Files that already have text are skipped. The steps and settings are the ones
the class project used for the 76 files in ocr_data_output.
"""

import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

DARKER_THAN = 140


def one_thread_each():
    """Stop Tesseract from starting a thread per core for every page.

    With one page per core already, the extra threads only wait for each
    other.
    """
    os.environ["OMP_THREAD_LIMIT"] = "1"


def count_pages(path):
    """Return the number of pages in one PDF."""
    import pymupdf

    with pymupdf.open(path) as document:
        return len(document)


def read_page(path, number):
    """Return the text of one page."""
    import pymupdf
    import pytesseract
    from PIL import Image

    with pymupdf.open(path) as document:
        picture = document[number].get_pixmap(matrix=pymupdf.Matrix(2, 2))
    image = Image.frombytes(
        "RGB", [picture.width, picture.height], picture.samples)
    image = image.convert("L").point(
        lambda shade: 0 if shade < DARKER_THAN else 255)
    return pytesseract.image_to_string(image, config="--psm 6")


def read_pdf(path, pool):
    """Return the text of every page of one PDF, read side by side."""
    pages = range(count_pages(path))
    return "\n".join(pool.map(read_page, repeat(path), pages))


def main():
    """Read every PDF in a folder that has no text file yet."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdfs", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--jobs", type=int,
                        help="pages to read at once (default: one per core)")
    options = parser.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(options.jobs,
                             initializer=one_thread_each) as pool:
        for path in sorted(options.pdfs.glob("*.pdf")):
            target = options.out / f"{path.stem}_ocr.txt"
            if target.exists():
                continue
            print(path.name, flush=True)
            target.write_text(read_pdf(path, pool), encoding="utf-8")


if __name__ == "__main__":
    main()
