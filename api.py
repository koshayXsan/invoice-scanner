import os
from contextlib import asynccontextmanager
from datetime import datetime, time, timezone

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from auth import create_token, get_current_user, verify_password
from db import Scan, User, get_db, init_db
from scanner.extract import extract_invoice
from scanner.models import Invoice
from scanner.pdf_text import read_pdf
from scanner.validate import check_invoice

load_dotenv()

MAX_UPLOAD_MB = 10
DAILY_SCAN_LIMIT = int(os.getenv("DAILY_SCAN_LIMIT", "20"))


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield


app = FastAPI(title="Invoice Scanner API", lifespan=lifespan)


class ScanResult(BaseModel):
    file: str
    used_ocr: bool
    invoice: Invoice
    warnings: list[str]


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


def scans_today(db, user):
    # the limit resets at midnight UTC
    start = datetime.combine(datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc)
    return db.scalar(
        select(func.count(Scan.id)).where(Scan.user_id == user.id, Scan.created_at >= start)
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    # OAuth2 forms call it "username", we use the email
    user = db.scalar(select(User).where(User.email == form.username.lower().strip()))
    if not user or not user.is_active or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Wrong email or password")
    return Token(access_token=create_token(user.id))


@app.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    used = scans_today(db, user)
    return {"email": user.email, "scans_today": used, "daily_limit": DAILY_SCAN_LIMIT}


# A plain def (not async) so FastAPI runs it in a worker thread.
# OCR and the Gemini call are slow and would otherwise block other requests.
@app.post("/scan", response_model=ScanResult)
def scan(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if scans_today(db, user) >= DAILY_SCAN_LIMIT:
        raise HTTPException(status_code=429, detail=f"Daily limit of {DAILY_SCAN_LIMIT} scans reached")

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

    filename = file.filename or "upload.pdf"

    # Count the scan before calling Gemini, since a failed call can still use quota
    db.add(Scan(user_id=user.id, filename=filename))
    db.commit()

    try:
        invoice = extract_invoice(text)
    except Exception as e:
        print(f"Extraction failed for {filename}: {e}")
        raise HTTPException(status_code=502, detail="The extraction service failed, try again later")

    return ScanResult(
        file=filename,
        used_ocr=used_ocr,
        invoice=invoice,
        warnings=check_invoice(invoice),
    )
