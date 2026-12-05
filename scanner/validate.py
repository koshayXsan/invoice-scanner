import re
from datetime import date

GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
IRN_RE = re.compile(r"^[0-9a-fA-F]{64}$")

# Allow small rounding differences on totals
TOLERANCE = 1.0

# Any number in the text, including 1,234.50 and Indian style 2,74,033.76
NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")

AMOUNT_FIELDS = {
    "taxable_amount": "Taxable amount",
    "cgst_amount": "CGST",
    "sgst_amount": "SGST",
    "igst_amount": "IGST",
    "total_tax_amount": "Total tax",
    "tcs_amount": "TCS",
    "invoice_amount": "Invoice total",
}
ID_FIELDS = {
    "invoice_number": "Invoice number",
    "po_number": "PO number",
    "vendor_gstin": "Vendor GSTIN",
    "receiver_gstin": "Receiver GSTIN",
    "irn_number": "IRN",
}


def _close(a, b):
    return abs(a - b) <= TOLERANCE


def _valid_gstin(value):
    return bool(value and GSTIN_RE.match(value))


def check_grounding(inv, text):
    """Flag values the model returned that don't appear anywhere in the document.

    The model can fill a field by calculating it or guessing. Those values may
    still be right, but the user should know they weren't printed on the invoice.
    Dates and names are skipped since the model is asked to reformat them.
    """
    warnings = []

    numbers = set()
    for match in NUMBER_RE.findall(text):
        try:
            numbers.add(round(float(match.replace(",", "")), 2))
        except ValueError:
            pass

    for field, label in AMOUNT_FIELDS.items():
        value = getattr(inv, field)
        if value is not None and round(value, 2) not in numbers:
            warnings.append(f"{label} {value:,.2f} isn't in the document, it may have been calculated or misread")

    squashed = re.sub(r"\s", "", text).upper()
    for field, label in ID_FIELDS.items():
        value = getattr(inv, field)
        if value and re.sub(r"\s", "", value).upper() not in squashed:
            warnings.append(f"{label} '{value}' isn't in the document, check it against the original")

    return warnings


def check_invoice(inv, text=None):
    """Return a list of warnings. An empty list means nothing looked wrong.

    Pass the document text to also check that values actually appear in it.
    """
    warnings = []

    for label, value in [("Vendor GSTIN", inv.vendor_gstin), ("Receiver GSTIN", inv.receiver_gstin)]:
        if value and not _valid_gstin(value):
            warnings.append(f"{label} '{value}' is not a valid GSTIN format")

    if inv.irn_number and not IRN_RE.match(inv.irn_number):
        warnings.append("IRN should be 64 hex characters")

    if inv.invoice_date:
        try:
            d = date.fromisoformat(inv.invoice_date)
            if d > date.today():
                warnings.append(f"Invoice date {d} is in the future")
        except ValueError:
            warnings.append(f"Could not read invoice date '{inv.invoice_date}'")
    else:
        warnings.append("Invoice date missing")

    if not inv.invoice_number:
        warnings.append("Invoice number missing")

    # Intra-state invoices use CGST + SGST, inter-state use IGST. Not both.
    if inv.igst_amount and (inv.cgst_amount or inv.sgst_amount):
        warnings.append("Has both IGST and CGST/SGST, one of them is probably wrong")

    # GSTIN starts with the state code. Same state -> CGST + SGST, different -> IGST.
    if _valid_gstin(inv.vendor_gstin) and _valid_gstin(inv.receiver_gstin):
        same_state = inv.vendor_gstin[:2] == inv.receiver_gstin[:2]
        if same_state and inv.igst_amount:
            warnings.append("Vendor and receiver are in the same state but IGST was charged")
        if not same_state and (inv.cgst_amount or inv.sgst_amount):
            warnings.append("Vendor and receiver are in different states but CGST/SGST was charged")

    taxes = [inv.cgst_amount, inv.sgst_amount, inv.igst_amount]
    if inv.total_tax_amount is not None and any(t is not None for t in taxes):
        tax_sum = sum(t or 0 for t in taxes)
        if not _close(tax_sum, inv.total_tax_amount):
            warnings.append(f"Tax parts add up to {tax_sum:.2f} but total tax is {inv.total_tax_amount:.2f}")

    if inv.invoice_amount is not None and inv.taxable_amount is not None:
        expected = inv.taxable_amount + (inv.total_tax_amount or 0) + (inv.tcs_amount or 0)
        if not _close(expected, inv.invoice_amount):
            warnings.append(f"Taxable + tax + TCS = {expected:.2f} but invoice amount is {inv.invoice_amount:.2f}")

    if text:
        warnings += check_grounding(inv, text)

    return warnings
