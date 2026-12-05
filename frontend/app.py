import json
import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
# The free hosting tier sleeps when idle, so the first request can take a while
TIMEOUT = 90

FIELD_LABELS = {
    "invoice_number": "Invoice number",
    "invoice_date": "Invoice date",
    "po_number": "PO number",
    "vendor_name": "Vendor",
    "vendor_gstin": "Vendor GSTIN",
    "vendor_code": "Vendor code",
    "receiver_name": "Receiver",
    "receiver_gstin": "Receiver GSTIN",
    "taxable_amount": "Taxable amount",
    "cgst_amount": "CGST",
    "sgst_amount": "SGST",
    "igst_amount": "IGST",
    "total_tax_amount": "Total tax",
    "tcs_amount": "TCS",
    "invoice_amount": "Invoice total",
    "irn_number": "IRN",
    "remarks": "Remarks",
}

st.set_page_config(page_title="Invoice Scanner", page_icon="🧾", layout="centered")


def api(method, path, **kwargs):
    headers = kwargs.pop("headers", {})
    if "token" in st.session_state:
        headers["Authorization"] = f"Bearer {st.session_state.token}"
    try:
        resp = requests.request(method, API_URL + path, headers=headers, timeout=TIMEOUT, **kwargs)
    except requests.RequestException:
        st.error("Can't reach the server. It may be waking up, try again in a minute.")
        st.stop()

    if resp.status_code == 401 and "token" in st.session_state:
        # token expired, send them back to the login screen
        st.session_state.clear()
        st.session_state.expired = True
        st.rerun()
    return resp


def error_message(resp):
    try:
        return resp.json().get("detail", resp.text)
    except ValueError:
        return resp.text


def show_invoice(result, where):
    invoice = result["invoice"]

    if result["warnings"]:
        for w in result["warnings"]:
            st.warning(w)
    else:
        st.success("All checks passed")

    rows = [
        {"Field": label, "Value": str(invoice.get(key))}
        for key, label in FIELD_LABELS.items()
        if invoice.get(key) is not None
    ]
    if rows:
        st.table(rows)
    else:
        st.info("No invoice fields could be found in this file.")

    if result.get("used_ocr"):
        st.caption("This file was a scan, so the text was read with OCR.")

    st.download_button(
        "Download JSON",
        data=json.dumps(result, indent=2, default=str),
        file_name=f"{result['file'].rsplit('.', 1)[0]}.json",
        mime="application/json",
        # the same scan can show up in both tabs, so the key needs the tab name
        key=f"download-{where}-{result['id']}",
    )


def login_page():
    st.title("🧾 Invoice Scanner")
    st.write("Pull invoice numbers, GST amounts and totals out of PDF invoices.")

    if st.session_state.pop("expired", False):
        st.warning("Your session expired. Please log in again.")

    with st.form("login"):
        email = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in")

    if submitted:
        with st.spinner("Logging in..."):
            resp = api("POST", "/login", data={"username": email, "password": password})
        if resp.ok:
            st.session_state.token = resp.json()["access_token"]
            st.rerun()
        else:
            st.error(error_message(resp))

    st.caption("Accounts are invite-only.")


def scan_tab():
    uploaded = st.file_uploader("Upload an invoice PDF", type=["pdf"])
    if uploaded and st.button("Scan", type="primary"):
        with st.spinner("Reading the invoice..."):
            resp = api(
                "POST", "/scan",
                files={"file": (uploaded.name, uploaded.getvalue(), "application/pdf")},
            )
        if resp.ok:
            st.session_state.last_result = resp.json()
        else:
            st.session_state.pop("last_result", None)
            st.error(error_message(resp))

    if "last_result" in st.session_state:
        st.subheader(st.session_state.last_result["file"])
        show_invoice(st.session_state.last_result, "scan")


def history_tab():
    resp = api("GET", "/invoices")
    if not resp.ok:
        st.error(error_message(resp))
        return

    scans = resp.json()
    if not scans:
        st.info("No scans yet.")
        return

    st.dataframe(
        [
            {
                "ID": s["id"],
                "File": s["file"],
                "Invoice": s["invoice_number"],
                "Vendor": s["vendor_name"],
                "Total": s["invoice_amount"],
                "Warnings": s["warning_count"],
                "Scanned": s["created_at"][:16].replace("T", " "),
            }
            for s in scans
        ],
        hide_index=True,
        width="stretch",
    )

    options = {f"#{s['id']} · {s['file']}": s["id"] for s in scans}
    choice = st.selectbox("Open a past scan", list(options))
    if choice:
        detail = api("GET", f"/invoices/{options[choice]}")
        if detail.ok:
            show_invoice(detail.json(), "history")
        else:
            st.error(error_message(detail))


def main_page():
    me = api("GET", "/me").json()

    with st.sidebar:
        st.write(f"Logged in as **{me['email']}**")
        st.progress(
            min(me["scans_today"] / me["daily_limit"], 1.0),
            text=f"{me['scans_today']} of {me['daily_limit']} scans used today",
        )
        if st.button("Log out"):
            st.session_state.clear()
            st.rerun()

    st.title("🧾 Invoice Scanner")
    scan, history = st.tabs(["Scan", "Past scans"])
    with scan:
        scan_tab()
    with history:
        history_tab()


if "token" in st.session_state:
    main_page()
else:
    login_page()
