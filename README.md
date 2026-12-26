# Cognitive Invoice & Expense Automator

An AI-powered workflow automation app that extracts structured data from unstructured invoice text/files, applies deterministic business rules, and logs audit results in DuckDB.

## Features
- **LLM Structured Extraction:** Uses Google GenAI API (`gemini-3.5-flash-lite`) to convert raw invoice text or uploaded `.txt` files into validated JSON (`invoice_id`, `vendor`, `invoice_date`, `amount`, `currency`, `category`).
- **Business-Rule Engine:** Automatically checks for duplicate invoice IDs and routes invoices above `₹50,000` for manager approval (`Auto-Approved`, `Needs Manager Approval`, or `Duplicate - Flagged`).
- **Persistent Audit Log:** Stores processed records in a local DuckDB database with a live Streamlit metrics dashboard.

## Tech Stack
- **Python**, **Streamlit**, **DuckDB**, **Pandas**, **Google GenAI API** (`google-genai`), **python-dotenv**

## Run Locally
```bash
pip install -r requirements.txt
# Add GEMINI_API_KEY=your_key to a .env file
streamlit run app.py
