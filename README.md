# DocuFlow Extractor — Ephemeral Invoice, Receipt & PO Parser 🧾

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B.svg)](https://streamlit.io/)
[![License](https://img.shields.io/badge/License-MIT-brightgreen.svg)](LICENSE)

A **100% free-to-run, privacy-first** document extraction tool that converts invoices, receipts, and purchase orders (PDF, TXT, or images) into validated **JSON** and **accounting-ready CSV**—with **zero surprise API costs**, **ephemeral zero-retention file handling**, and a **scalable FastAPI + Streamlit architecture**.

---

## 🌟 Key Design Guarantees

1. **\$0 Surprise Cost Guarantee (Local-First Default):**
   - Runs completely offline out of the box using deterministic PDF/text parsing (`pypdf` + regex + financial math reconciliation).
   - Optional free-tier **Gemini Vision** (`GEMINI_API_KEY`) or **Groq** (`GROQ_API_KEY`) keys are strictly opt-in and never required.
2. **Privacy-by-Design (Ephemeral Processing):**
   - Uploaded files are processed via `ephemeral_temp_file()` and **deleted immediately inside a `finally:` block**—no user financial documents are stored on disk or in a database.
3. **Abuse & Cost Guardrails:**
   - Enforces a **5 MB max file size**, **10-page PDF cap**, strict extension allowlist (`.pdf`, `.txt`, `.png`, `.jpg`, `.jpeg`), filename sanitization against path traversal, and per-IP sliding-window rate limiting.
4. **Legally Safe Framing:**
   - Pure data-formatting automation (not tax, legal, or financial advice) with explicit **human-in-the-loop verification notices** and an MIT License.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[User Upload: PDF / TXT / Image] --> B[Security & Size Validator]
    B --> C[Ephemeral Temp File]
    C --> D{File Type & Keys}
    D -->|PDF / TXT| E[Local Free Parser: pypdf + Regex]
    D -->|Image + Free Gemini Key| F[Gemini Flash Vision]
    E -->|Low Confidence + Free Groq Key| G[Groq Llama Fallback]
    E --> H[Math Reconciliation & Confidence Score]
    F --> H
    G --> H
    C -->|finally: unlink| I[Immediate File Deletion]
    H --> J[Structured JSON / Accounting CSV]
```

---

## 🚀 Quickstart

### 1. Clone & Create Virtual Environment
```bash
git clone https://github.com/<your-username>/docuflow-extractor.git
cd docuflow-extractor

python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# Linux/macOS:
source venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the Test Suite
```bash
pytest -v
```

### 4. Launch the Streamlit Dashboard
```bash
streamlit run app.py
```

### 5. Launch the Scalable FastAPI Backend (Optional)
```bash
uvicorn src.api:app --reload --port 8000
```
* Interactive API docs: `http://localhost:8000/docs`
* Endpoints: `GET /health`, `POST /extract`, `POST /extract/csv`, `POST /jobs`, `GET /jobs/{job_id}`

---

## 📂 Project Structure

```
docuflow-extractor/
├── app.py                   # Interactive Streamlit Dashboard (Single + Batch CSV)
├── create_sample_data.py    # Synthetic, copyright-free sample invoice/receipt generator
├── requirements.txt         # Python dependencies
├── .env.example             # Optional free-tier API key template
├── LICENSE                  # MIT License
├── TERMS_AND_PRIVACY.md     # Privacy & Terms template for exhibition/deployment
├── sample_data/             # Synthetic test invoices & receipts
├── src/
│   ├── api.py               # FastAPI service with rate limiting & async /jobs queue
│   ├── exporter.py          # Accounting-ready CSV & JSON formatter
│   ├── llm_extractor.py     # Local-first orchestrator + optional free Gemini/Groq fallback
│   ├── local_parser.py      # 100% free offline parser + math reconciliation
│   ├── models.py            # Pydantic v2 schemas & validation summaries
│   └── security.py          # Ephemeral file context manager, sanitizer & rate limiter
└── tests/
    ├── test_api.py          # FastAPI endpoint integration tests
    ├── test_exporter.py     # CSV flattening & export tests
    ├── test_local_parser.py # Parser & math-check unit tests
    └── test_security.py     # Security, size limit & ephemeral deletion tests
```

---

## ⚖️ Disclaimer
DocuFlow Extractor is a data-formatting utility provided **"AS IS"** under the MIT License. It does **not** provide tax, accounting, legal, or financial advice. Always verify extracted figures before filing taxes or recording financial entries.
