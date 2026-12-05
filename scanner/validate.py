import re
from datetime import date

GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
IRN_RE = re.compile(r"^[0-9a-fA-F]{64}$")

# Allow small rounding differences on totals
TOLERANCE = 1.0


def _close(a, b):
    return abs(a - b) <= TOLERANCE


def _valid_gstin(value):
    return bool(value and GSTIN_RE.match(value))


def check_invoice(inv):
    """Return a list of warnings. An empty list means nothing looked wrong."""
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

    return warnings
