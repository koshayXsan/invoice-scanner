import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from scanner.excel import add_row, open_sheet
from scanner.extract import extract_invoice
from scanner.pdf_text import read_pdf
from scanner.validate import check_invoice


def find_pdfs(inputs):
    pdfs = []
    for item in inputs:
        p = Path(item)
        if p.is_dir():
            pdfs.extend(sorted(p.glob("*.pdf")))
        elif p.suffix.lower() == ".pdf":
            pdfs.append(p)
        else:
            print(f"Skipping {p} (not a PDF)")
    return pdfs


def main():
    load_dotenv()

    parser = argparse.ArgumentParser(description="Extract invoice fields from PDFs into Excel")
    parser.add_argument("inputs", nargs="+", help="PDF files or folders of PDFs")
    parser.add_argument("--excel", default="output/invoices.xlsx",
                        help="Excel file to append to (created if it doesn't exist)")
    parser.add_argument("--json-dir", default="output/json", help="Where to save one JSON per invoice")
    args = parser.parse_args()

    pdfs = find_pdfs(args.inputs)
    if not pdfs:
        print("No PDFs found.")
        return

    Path(args.excel).parent.mkdir(parents=True, exist_ok=True)
    json_dir = Path(args.json_dir)
    json_dir.mkdir(parents=True, exist_ok=True)

    wb, ws = open_sheet(args.excel)
    done, failed = 0, []

    for pdf in pdfs:
        print(f"\n{pdf.name}")
        try:
            text, used_ocr = read_pdf(pdf)
            if used_ocr:
                print("  scanned pages found, used OCR")

            invoice = extract_invoice(text)
            if not invoice.is_invoice:
                print("  SKIPPED: doesn't look like an invoice")
                failed.append(pdf.name)
                continue
            warnings = check_invoice(invoice, text)
        except Exception as e:
            # one bad file shouldn't stop the whole batch
            print(f"  FAILED: {e}")
            failed.append(pdf.name)
            continue

        add_row(ws, invoice, pdf.name, warnings)

        result = {"file": pdf.name, "invoice": invoice.model_dump(exclude={"is_invoice"}), "warnings": warnings}
        (json_dir / f"{pdf.stem}.json").write_text(json.dumps(result, indent=2))

        for field, value in invoice.model_dump(exclude={"is_invoice"}).items():
            if value is not None:
                print(f"  {field:18} {value}")
        for w in warnings:
            print(f"  ! {w}")
        done += 1

    wb.save(args.excel)
    print(f"\nDone: {done} processed, {len(failed)} failed or skipped. Saved to {args.excel}")
    if failed:
        print("Failed or skipped: " + ", ".join(failed))


if __name__ == "__main__":
    main()
