"""Turn scanned PDFs into text. Only needed for new files.

    pip install pytesseract PyMuPDF pillow
    python ocr.py folder_of_pdfs ocr_data_output

Tesseract itself must be installed too. W12345.pdf becomes W12345_ocr.txt.
Files that already have text are skipped. The steps and settings are the ones
the class project used for the 76 files in ocr_data_output.
"""

import argparse
from pathlib import Path

DARKER_THAN = 140


def read_pdf(path):
    """Return the text of every page of one PDF."""
    import fitz
    import pytesseract
    from PIL import Image

    pages = []
    with fitz.open(path) as document:
        for page in document:
            picture = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            image = Image.frombytes(
                "RGB", [picture.width, picture.height], picture.samples)
            image = image.convert("L").point(
                lambda shade: 0 if shade < DARKER_THAN else 255)
            pages.append(pytesseract.image_to_string(image,
                                                     config="--psm 6"))
    return "\n".join(pages)


def main():
    """Read every PDF in a folder that has no text file yet."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdfs", type=Path)
    parser.add_argument("out", type=Path)
    options = parser.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    for path in sorted(options.pdfs.glob("*.pdf")):
        target = options.out / f"{path.stem}_ocr.txt"
        if target.exists():
            continue
        print(path.name)
        target.write_text(read_pdf(path), encoding="utf-8")


if __name__ == "__main__":
    main()
