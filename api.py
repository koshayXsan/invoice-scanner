from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel

from scanner.extract import extract_invoice
from scanner.models import Invoice
from scanner.pdf_text import read_pdf
from scanner.validate import check_invoice

load_dotenv()

MAX_UPLOAD_MB = 10

app = FastAPI(title="Invoice Scanner API")


class ScanResult(BaseModel):
    file: str
    used_ocr: bool
    invoice: Invoice
    warnings: list[str]


@app.get("/health")
def health():
    return {"status": "ok"}


# A plain def (not async) so FastAPI runs it in a worker thread.
# OCR and the Gemini call are slow and would otherwise block other requests.
@app.post("/scan", response_model=ScanResult)
def scan(file: UploadFile = File(...)):
    data = file.file.read()

    if not data.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="File must be a PDF")
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"PDF is larger than {MAX_UPLOAD_MB} MB")

    try:
        text, used_ocr = read_pdf(data)
    except Exception:
        raise HTTPException(status_code=400, detail="Could not open the PDF, it may be damaged")

    if not text.strip():
        raise HTTPException(status_code=422, detail="No readable text found in the PDF")

    try:
        invoice = extract_invoice(text)
    except Exception as e:
        print(f"Extraction failed for {file.filename}: {e}")
        raise HTTPException(status_code=502, detail="The extraction service failed, try again later")

    return ScanResult(
        file=file.filename or "upload.pdf",
        used_ocr=used_ocr,
        invoice=invoice,
        warnings=check_invoice(invoice),
    )
