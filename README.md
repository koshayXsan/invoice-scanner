# Invoice Scanner

Pulls key fields out of PDF invoices (invoice number, dates, GST amounts, GSTINs, totals) and writes them to an Excel sheet.

Based on a team project from my final year at VIT. This is my own standalone version with structured extraction and validation.

## How it works

1. **Read the PDF.** Text is pulled straight from the PDF with PyMuPDF. If a page has almost no text it's probably a scan, so that page goes through Tesseract OCR instead.
2. **Extract fields.** The text is sent to Gemini with a fixed schema, so it comes back as structured JSON instead of free text.
3. **Validate.** Rule-based checks catch things the model might get wrong:
   - GSTIN and IRN format (regex)
   - date format, and dates in the future
   - CGST + SGST + IGST adds up to the total tax
   - taxable amount + tax + TCS adds up to the invoice total
   - same state (from the GSTIN prefix) should mean CGST/SGST, different states should mean IGST
4. **Save.** One row per invoice in Excel (with a Warnings column), plus a JSON file per invoice.

If one PDF fails, the rest of the batch still runs.

## Setup

```bash
brew install tesseract
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then put your Gemini API key in .env
```

Get a key from [Google AI Studio](https://aistudio.google.com).

## Usage

```bash
python main.py samples/
python main.py invoice1.pdf invoice2.pdf --excel output/march.xlsx
```

`--excel` appends to an existing workbook if it exists, so you can point it at a master sheet.

## API

There's also a small FastAPI server that does the same thing for one uploaded PDF.

```bash
uvicorn api:app --reload
```

Then open http://localhost:8000/docs to try it in the browser.

| Endpoint | What it does |
|---|---|
| `GET /health` | Returns `{"status": "ok"}` |
| `POST /scan` | Upload a PDF, get back the extracted fields and any warnings as JSON |

Errors: `400` if the file isn't a readable PDF, `413` if it's over 10 MB, `422` if no text could be found, `502` if the Gemini call fails.

## Notes

- The files in `samples/` are made up. Don't run real invoices through the free Gemini tier, since free-tier data can be used by Google.
- Totals allow a ±1.00 difference for rounding.
