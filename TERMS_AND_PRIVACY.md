# Terms of Service & Privacy Notice (Template)

> **Note:** This document explains the privacy-by-design and liability-limiting principles built into **DocuFlow Extractor** for GitHub exhibition and future deployment.

## 1. Data Privacy & Zero Retention
* **Ephemeral Processing:** Uploaded files are written to an isolated temporary file solely for the duration of the extraction request and deleted immediately in a `finally:` block (`src/security.py`).
* **No Database Persistence:** The prototype does not store uploaded invoices, receipts, or extracted financial totals in any persistent database.
* **Third-Party APIs (Opt-In Only):** By default, all PDF and text parsing runs 100% locally. External APIs (Google Gemini or Groq) are only invoked if the user explicitly supplies their own API key.

## 2. Acceptable Use & Guardrails
* Maximum upload size is capped at **5 MB** per file and **10 pages** per PDF to prevent resource exhaustion.
* Only `.pdf`, `.txt`, `.png`, `.jpg`, and `.jpeg` files are accepted.

## 3. Limitation of Liability & Human Verification
* DocuFlow Extractor is a **data-formatting utility**, not a certified accounting, tax, or legal service.
* Extracted totals, tax amounts, dates, and line items may contain inaccuracies depending on document formatting.
* **Users must manually verify all extracted figures** before using them for bookkeeping, tax filings, payments, or audits.
* Provided **"AS IS"** without warranty of any kind under the [MIT License](LICENSE).
