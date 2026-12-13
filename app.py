"""Interactive Streamlit dashboard for DocuFlow Extractor."""

import json
import os
from pathlib import Path
from typing import List

import streamlit as st
from dotenv import load_dotenv

from src.exporter import to_csv_string
from src.llm_extractor import extract_document
from src.models import ExtractionResponse
from src.security import SecurityValidationError, ephemeral_temp_file, validate_upload

load_dotenv()

st.set_page_config(
    page_title="DocuFlow Extractor | Free Invoice & Receipt Parser",
    page_icon="🧾",
    layout="wide",
)

st.title("🧾 DocuFlow Extractor — Invoice, Receipt & PO Parser")
st.caption(
    "100% Free Local-First Extraction • Ephemeral Processing (Zero Data Retention) • CSV & JSON Export"
)

st.sidebar.header("⚙️ Engine & Cost Guardrails")
st.sidebar.success("Mode: 100% Free Local Parser ($0 Cost)")
gemini_key = st.sidebar.text_input(
    "Optional Gemini Free API Key (for scanned images)",
    value=os.getenv("GEMINI_API_KEY", ""),
    type="password",
)
groq_key = st.sidebar.text_input(
    "Optional Groq Free API Key (text fallback)",
    value=os.getenv("GROQ_API_KEY", ""),
    type="password",
)
st.sidebar.markdown("---")
st.sidebar.info(
    "**Privacy & Legal Notice:** Uploaded files are processed in a temporary "
    "file and deleted immediately after extraction. Always verify extracted "
    "figures before accounting or tax use."
)

tab1, tab2, tab3 = st.tabs(
    [
        "📄 Single Document Extractor",
        "📚 Batch CSV Exporter",
        "🛡️ Architecture, Scaling & Legal Safety",
    ]
)

with tab1:
    uploaded = st.file_uploader(
        "Upload an Invoice, Receipt, or Purchase Order (PDF, TXT, PNG, JPG — max 5 MB)",
        type=["pdf", "txt", "png", "jpg", "jpeg"],
    )

    sample_dir = Path("sample_data")
    sample_files = sorted(sample_dir.glob("*")) if sample_dir.exists() else []
    selected_sample = None
    if sample_files:
        sample_names = ["(None)"] + [f.name for f in sample_files]
        choice = st.selectbox("Or test immediately with a built-in synthetic sample:", sample_names)
        if choice != "(None)":
            selected_sample = sample_dir / choice

    target_name = None
    target_bytes = None
    if uploaded is not None:
        target_name = uploaded.name
        target_bytes = uploaded.getvalue()
    elif selected_sample is not None:
        target_name = selected_sample.name
        target_bytes = selected_sample.read_bytes()

    if target_name and target_bytes is not None:
        try:
            safe_name = validate_upload(target_name, target_bytes)
            with ephemeral_temp_file(safe_name, target_bytes) as temp_path:
                extracted = extract_document(
                    temp_path, gemini_api_key=gemini_key, groq_api_key=groq_key
                )
            resp = ExtractionResponse(
                filename=safe_name,
                ephemeral_deleted=not temp_path.exists(),
                data=extracted,
            )

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Vendor", extracted.vendor_name or "N/A")
            col2.metric("Document #", extracted.document_number or "N/A")
            col3.metric("Total", f"{extracted.currency} {extracted.total}" if extracted.total is not None else "N/A")
            col4.metric("Confidence", f"{int(extracted.validation.confidence_score * 100)}%")

            if extracted.validation.math_consistent:
                st.success("Math Check Passed: Subtotal + Tax matches Total.")
            else:
                st.warning("Please review numbers manually before accounting use.")

            for warn in extracted.validation.warnings:
                st.info(f"Note: {warn}")

            st.subheader("Structured Output")
            st.json(json.loads(resp.model_dump_json()))

            dl1, dl2 = st.columns(2)
            dl1.download_button(
                "⬇️ Download JSON",
                data=resp.model_dump_json(indent=2),
                file_name=f"{Path(safe_name).stem}.json",
                mime="application/json",
            )
            dl2.download_button(
                "⬇️ Download Accounting CSV",
                data=to_csv_string([resp]),
                file_name=f"{Path(safe_name).stem}.csv",
                mime="text/csv",
            )
        except SecurityValidationError as err:
            st.error(f"Validation rejected file: {err}")

with tab2:
    batch_files = st.file_uploader(
        "Upload multiple documents to export one consolidated CSV",
        type=["pdf", "txt", "png", "jpg", "jpeg"],
        accept_multiple_files=True,
    )
    if batch_files:
        results: List[ExtractionResponse] = []
        for f in batch_files:
            try:
                content = f.getvalue()
                safe_name = validate_upload(f.name, content)
                with ephemeral_temp_file(safe_name, content) as temp_path:
                    extracted = extract_document(
                        temp_path, gemini_api_key=gemini_key, groq_api_key=groq_key
                    )
                results.append(
                    ExtractionResponse(
                        filename=safe_name,
                        ephemeral_deleted=not temp_path.exists(),
                        data=extracted,
                    )
                )
            except SecurityValidationError as err:
                st.warning(f"Skipped {f.name}: {err}")

        if results:
            csv_output = to_csv_string(results)
            st.success(f"Processed {len(results)} document(s) ephemerally.")
            st.text_area("CSV Preview", csv_output, height=220)
            st.download_button(
                "⬇️ Download Consolidated CSV",
                data=csv_output,
                file_name="docuflow_batch_export.csv",
                mime="text/csv",
            )

with tab3:
    st.markdown(
        """
### Built-In Safety, Cost & Scalability Guardrails
1. **Zero Surprise Costs (`$0` Default):** Runs 100% locally using deterministic PDF/text parsing (`pypdf` + regex + math reconciliation). Optional API keys are strictly opt-in.
2. **Ephemeral File Handling:** Every upload is written via `ephemeral_temp_file()` and deleted immediately inside a `finally:` block.
3. **Abuse & DoS Protection:** Enforces a 5 MB max file limit, 10-page PDF cap, strict extension allowlist, and per-IP sliding-window rate limiting on the FastAPI backend.
4. **Human-in-the-Loop Legal Framing:** Pure data formatting tool (not tax, legal, or financial advice) with explicit verification notices.
5. **Production Scaling Path:** Decoupled FastAPI backend (`src/api.py`) includes an async `/jobs` queue pattern ready for Redis/Celery workers and cloud auto-scaling.
"""
    )
