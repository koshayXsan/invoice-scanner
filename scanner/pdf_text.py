import io

import pymupdf
import pytesseract
from PIL import Image

# If a page has less text than this, treat it as a scan and OCR it instead
MIN_TEXT_CHARS = 30


def ocr_page(page, dpi=300):
    pix = page.get_pixmap(dpi=dpi)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    return pytesseract.image_to_string(img)


def read_pdf(source):
    """Return the text of every page, using OCR only for pages that need it.

    source can be a file path or the raw bytes of a PDF (e.g. an upload).
    """
    if isinstance(source, bytes):
        doc = pymupdf.open(stream=source, filetype="pdf")
    else:
        doc = pymupdf.open(source)

    pages = []
    ocr_used = False

    with doc:
        for page in doc:
            text = page.get_text("text")
            if len(text.strip()) < MIN_TEXT_CHARS:
                text = ocr_page(page)
                ocr_used = True
            pages.append(text)

    return "\n\n".join(pages), ocr_used
