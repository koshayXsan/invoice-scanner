# Invoice Scanner

A web app and API that pull key fields out of PDF invoices (invoice number, dates, GST amounts, GSTINs, totals), check them for mistakes, and keep a history of every scan. There's also a command-line tool that batch-processes a folder of PDFs into Excel.

Based on a team project from my final year at VIT. This is my own standalone version with structured extraction and validation.

**Live demo:** https://invoice-scanner-app-0kd0.onrender.com (accounts are invite-only; runs on free tiers, so the first load after a while can take up to a minute while it wakes up)

API docs: https://invoice-scanner-rj7o.onrender.com/docs

## Architecture

```
Browser ──► Streamlit front end ──► FastAPI service ──► Gemini (field extraction)
                (Render)            (Render, Docker,  └► Postgres (users + scan history, Neon)
                                     Tesseract OCR)
```

- The front end only talks to the API. It never sees the database or the Gemini key.
- The API is the only thing that holds secrets. They are set as environment variables on the host, never in the repo.

## How it works

1. **Read the PDF.** Text is pulled straight from the PDF with PyMuPDF. If a page has almost no text it's probably a scan, so that page goes through Tesseract OCR instead.
2. **Extract fields.** The text is sent to Gemini with a fixed schema, so it comes back as structured JSON instead of free text.
3. **Validate.** Rule-based checks catch things the model might get wrong:
   - GSTIN and IRN format (regex)
   - date format, and dates in the future
   - CGST + SGST + IGST adds up to the total tax
   - taxable amount + tax + TCS adds up to the invoice total
   - same state (from the GSTIN prefix) should mean CGST/SGST, different states should mean IGST
   - every amount and ID the model returns must actually appear in the document text, so values the model calculated or guessed get flagged
4. **Save.** The API stores each scan and its warnings in Postgres. The command-line tool writes one row per invoice to Excel (with a Warnings column) plus a JSON file per invoice, and if one PDF fails the rest of the batch still runs.

## Running it

A FastAPI server that scans one uploaded PDF per request. There's no public sign-up: accounts are created by the admin, and each account gets a daily scan limit so the Gemini quota can't be drained.

### Run with Docker (recommended)

Needs Docker Desktop and a `.env` file (copy `.env.example`).

```bash
docker compose up --build -d                                       # Postgres, API and front end
docker compose exec api python manage_users.py add you@example.com # asks for a password
```

Docker Compose runs three containers: `db` (Postgres), `api` (FastAPI) and `web` (the Streamlit front end at http://localhost:8501).

### Web front end

`frontend/app.py` is a small Streamlit app that only talks to the API: log in, upload a PDF, see the fields and warnings, and browse past scans. It has no access to the database or the Gemini key. It finds the API through `API_URL`.

```bash
pip install -r frontend/requirements.txt
API_URL=http://localhost:8000 streamlit run frontend/app.py
```

### Run without Docker for the API

```bash
docker compose up -d db                       # still need Postgres
python manage_users.py add you@example.com
uvicorn api:app --reload
```

Then open http://localhost:8501 for the web app, or http://localhost:8000/docs to call the API directly (click **Authorize** and log in first).

| Endpoint | Auth | What it does |
|---|---|---|
| `GET /health` | no | Returns `{"status": "ok"}` |
| `POST /login` | no | Email + password, returns a JWT access token |
| `GET /me` | yes | Your email and how many scans you've used today |
| `POST /scan` | yes | Upload a PDF, get back the extracted fields and any warnings |
| `GET /invoices` | yes | Your past scans, newest first |
| `GET /invoices/{id}` | yes | One past scan in full |

- Passwords are hashed with Argon2. Tokens are signed with `JWT_SECRET` and expire after `TOKEN_MINUTES`.
- Each user gets `DAILY_SCAN_LIMIT` scans per day (UTC), after which `/scan` returns `429`.
- Other errors: `401` bad or expired token, `400` not a readable PDF, `413` over 10 MB, `422` no text found, `502` Gemini call failed.
- `python manage_users.py disable <email>` turns off an account, `list` shows all accounts.
- Data lives in Postgres (run with `docker compose`). Every scan is saved with its result, and users can only see their own scans. Asking for someone else's scan returns `404`, the same as a scan that doesn't exist.
- Setting `DATABASE_URL=sqlite:///./app.db` still works for quick tests without Docker.

## Deployment

- **API:** Render web service built from the root `Dockerfile`. Health check on `/health`.
- **Front end:** a second Render web service built from `frontend/Dockerfile`, with `API_URL` pointing at the API.
- **Database:** Neon Postgres. `DATABASE_URL` is set on the API service. Plain `postgresql://` URLs are converted to the psycopg driver automatically.
- Every push to `main` redeploys both services.
- Accounts on the live database are created from a local machine with `DATABASE_URL=<neon url> python manage_users.py add <user>`.

## Command-line tool

### Setup

```bash
brew install tesseract
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then put your Gemini API key in .env
```

Get a key from [Google AI Studio](https://aistudio.google.com).

### Usage

```bash
python main.py samples/
python main.py invoice1.pdf invoice2.pdf --excel output/march.xlsx
```

`--excel` appends to an existing workbook if it exists, so you can point it at a master sheet.

## Notes

- The files in `samples/` are made up. Don't run real invoices through the free Gemini tier, since free-tier data can be used by Google.
- Totals allow a ±1.00 difference for rounding.
