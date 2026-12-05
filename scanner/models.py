from typing import Optional

from pydantic import BaseModel, Field


class Invoice(BaseModel):
    is_invoice: bool = Field(
        True, description="False if the document is not an invoice or bill at all (e.g. a paper, letter or form)"
    )
    po_number: Optional[str] = Field(None, description="Purchase order number")
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = Field(None, description="Invoice date in YYYY-MM-DD format")
    invoice_amount: Optional[float] = Field(None, description="Final amount payable, including tax")
    taxable_amount: Optional[float] = Field(None, description="Amount before tax")
    cgst_amount: Optional[float] = None
    sgst_amount: Optional[float] = None
    igst_amount: Optional[float] = None
    total_tax_amount: Optional[float] = None
    tcs_amount: Optional[float] = None
    irn_number: Optional[str] = Field(None, description="64 character e-invoice IRN")
    vendor_name: Optional[str] = None
    vendor_gstin: Optional[str] = None
    vendor_code: Optional[str] = None
    receiver_name: Optional[str] = None
    receiver_gstin: Optional[str] = None
    remarks: Optional[str] = None


# Column order for the Excel sheet. Matches the original master template.
COLUMNS = {
    "PO Number": "po_number",
    "Invoice Number": "invoice_number",
    "Invoice Amount": "invoice_amount",
    "Invoice Date": "invoice_date",
    "CGST Amount": "cgst_amount",
    "SGST Amount": "sgst_amount",
    "IGST Amount": "igst_amount",
    "Total Tax Amount": "total_tax_amount",
    "Taxable Amount": "taxable_amount",
    "TCS Amount": "tcs_amount",
    "IRN Number": "irn_number",
    "Receiver GSTIN": "receiver_gstin",
    "Receiver Name": "receiver_name",
    "Vendor GSTIN": "vendor_gstin",
    "Vendor Name": "vendor_name",
    "Remarks": "remarks",
    "Vendor Code": "vendor_code",
}
