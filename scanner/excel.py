from pathlib import Path

from openpyxl import Workbook, load_workbook

from .models import COLUMNS

EXTRA_COLUMNS = ["Source File", "Warnings"]


def open_sheet(path):
    """Open an existing workbook, or create one with the header row."""
    path = Path(path)
    if path.exists():
        wb = load_workbook(path)
        return wb, wb.active

    wb = Workbook()
    ws = wb.active
    ws.title = "Invoices"
    ws.append(list(COLUMNS) + EXTRA_COLUMNS)
    return wb, ws


def add_row(ws, invoice, source_file, warnings):
    row = []
    for field in COLUMNS.values():
        value = getattr(invoice, field)
        row.append("NA" if value is None else value)
    row.append(source_file)
    row.append("; ".join(warnings) if warnings else "")
    ws.append(row)
