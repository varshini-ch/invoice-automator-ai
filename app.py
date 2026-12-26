import json
import os
import duckdb
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# --- Database Setup ---
DB_PATH = "invoices.duckdb"

def init_db():
    con = duckdb.connect(DB_PATH)
    con.execute("""
        CREATE TABLE IF NOT EXISTS invoices (
            invoice_id VARCHAR,
            vendor VARCHAR,
            invoice_date VARCHAR,
            amount DOUBLE,
            currency VARCHAR,
            category VARCHAR,
            status VARCHAR,
            routing_reason VARCHAR
        )
    """)
    con.close()

def is_duplicate(invoice_id: str) -> bool:
    con = duckdb.connect(DB_PATH)
    count = con.execute(
        "SELECT COUNT(*) FROM invoices WHERE UPPER(invoice_id) = UPPER(?)",
        [invoice_id]
    ).fetchone()[0]
    con.close()
    return count > 0

def save_invoice(record: dict):
    con = duckdb.connect(DB_PATH)
    con.execute("""
        INSERT INTO invoices VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, [
        record["invoice_id"],
        record["vendor"],
        record["invoice_date"],
        float(record["amount"]),
        record["currency"],
        record["category"],
        record["status"],
        record["routing_reason"],
    ])
    con.close()

def load_invoices() -> pd.DataFrame:
    con = duckdb.connect(DB_PATH)
    df = con.execute("SELECT * FROM invoices").fetchdf()
    con.close()
    return df

# --- Business Rule Engine ---
APPROVAL_THRESHOLD = 50000.0

def apply_business_rules(data: dict) -> tuple[str, str]:
    inv_id = str(data.get("invoice_id", "")).strip()
    amount = float(data.get("amount", 0))

    if inv_id and is_duplicate(inv_id):
        return "Duplicate - Flagged", f"Invoice ID {inv_id} already exists in the system."
    if amount > APPROVAL_THRESHOLD:
        return "Needs Manager Approval", f"Amount ({amount:,.2f}) exceeds auto-approval limit of {APPROVAL_THRESHOLD:,.0f}."
    return "Auto-Approved", "Passed duplicate check and within auto-approval limit."

# --- Streamlit UI ---
init_db()
st.set_page_config(page_title="Invoice Process Automation", page_icon="📄", layout="wide")
st.title("Cognitive Invoice & Expense Automator")
st.caption("LLM-powered extraction + automated business-rule routing + DuckDB audit log.")

sample_invoice = """INVOICE #INV-2026-104
Vendor: CloudScale Technologies Pvt Ltd
Date: 2026-12-20
Service: Monthly Cloud Hosting & API Usage
Amount: 32500
Currency: INR"""

tab1, tab2 = st.tabs(["Process Invoice", "Audit Log & Metrics"])

with tab1:
    uploaded = st.file_uploader("Upload a .txt invoice (optional)", type=["txt"])
    default_text = uploaded.read().decode("utf-8") if uploaded else sample_invoice

    invoice_text = st.text_area("Invoice Text:", value=default_text, height=180)

    if st.button("Extract & Run Automation", type="primary"):
        if not invoice_text.strip():
            st.warning("Please provide invoice text.")
        else:
            with st.spinner("Extracting fields and applying business rules..."):
                prompt = f"""
Extract structured invoice data from the text below.
Return ONLY valid JSON with these exact keys:
{{
  "invoice_id": "string",
  "vendor": "string",
  "invoice_date": "YYYY-MM-DD",
  "amount": number,
  "currency": "INR | USD | EUR",
  "category": "IT/Cloud | Travel | Office Supplies | Consulting | Other"
}}

Invoice Text:
\"\"\"{invoice_text}\"\"\"
"""
                try:
                    response = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=prompt,
                    )
                    raw = response.text.strip().removeprefix("```json").removesuffix("```").strip()
                    extracted = json.loads(raw)

                    status, reason = apply_business_rules(extracted)
                    extracted["status"] = status
                    extracted["routing_reason"] = reason

                    save_invoice(extracted)

                    if status == "Auto-Approved":
                        st.success(f"**{status}** — {reason}")
                    elif status == "Needs Manager Approval":
                        st.warning(f"**{status}** — {reason}")
                    else:
                        st.error(f"**{status}** — {reason}")

                    st.json(extracted)

                except Exception as e:
                    st.error(f"Processing failed: {e}")

with tab2:
    df = load_invoices()
    if df.empty:
        st.info("No invoices processed yet. Run one in the 'Process Invoice' tab.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Processed", len(df))
        c2.metric("Auto-Approved", (df["status"] == "Auto-Approved").sum())
        c3.metric("Needs Approval", (df["status"] == "Needs Manager Approval").sum())
        c4.metric("Duplicates Flagged", (df["status"] == "Duplicate - Flagged").sum())

        st.dataframe(df, use_container_width=True)
