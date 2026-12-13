"""Orchestrates 100% free local extraction with optional free-tier Gemini/Groq fallback."""

import json
import os
import re
from pathlib import Path
from typing import Optional

from src.local_parser import (
    extract_text_from_file,
    parse_document_text,
    validate_extracted_document,
)
from src.models import DocumentType, ExtractedDocument, LineItem

STRUCTURED_EXTRACTION_PROMPT = """Extract structured accounting data from this invoice, receipt, or purchase order.
Return ONLY valid JSON matching this exact schema (no markdown fences, no commentary):
{
  "document_type": "invoice" | "receipt" | "purchase_order" | "unknown",
  "vendor_name": string | null,
  "document_number": string | null,
  "issue_date": string | null,
  "due_date": string | null,
  "currency": "USD" | "EUR" | "GBP" | "INR" | string,
  "subtotal": number | null,
  "tax": number | null,
  "total": number | null,
  "line_items": [
    {"description": string, "quantity": number, "unit_price": number, "amount": number}
  ]
}
"""


def _parse_json_payload(raw_text: str, engine_name: str) -> Optional[ExtractedDocument]:
    cleaned = raw_text.strip()
    fence_match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not fence_match:
        return None
    try:
        payload = json.loads(fence_match.group(0))
        items = [LineItem(**item) for item in payload.get("line_items", [])]
        doc = ExtractedDocument(
            document_type=DocumentType(payload.get("document_type", "unknown")),
            vendor_name=payload.get("vendor_name"),
            document_number=payload.get("document_number"),
            issue_date=payload.get("issue_date"),
            due_date=payload.get("due_date"),
            currency=payload.get("currency", "USD") or "USD",
            subtotal=payload.get("subtotal"),
            tax=payload.get("tax"),
            total=payload.get("total"),
            line_items=items,
            engine_used=engine_name,
        )
        doc.validation = validate_extracted_document(doc)
        return doc
    except Exception:
        return None


def _extract_image_with_gemini(image_path: Path, api_key: str) -> Optional[ExtractedDocument]:
    try:
        import google.generativeai as genai
        from PIL import Image

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.5-flash")
        img = Image.open(image_path)
        response = model.generate_content([STRUCTURED_EXTRACTION_PROMPT, img])
        return _parse_json_payload(response.text, engine_name="gemini_free_vision")
    except Exception:
        return None


def _extract_text_with_groq(text: str, api_key: str) -> Optional[ExtractedDocument]:
    try:
        import httpx

        resp = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": "llama-3.1-8b-instant",
                "temperature": 0.0,
                "messages": [
                    {"role": "system", "content": STRUCTURED_EXTRACTION_PROMPT},
                    {"role": "user", "content": text[:8000]},
                ],
            },
            timeout=20.0,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        return _parse_json_payload(content, engine_name="groq_free_llama")
    except Exception:
        return None


def extract_document(
    file_path: Path,
    gemini_api_key: Optional[str] = None,
    groq_api_key: Optional[str] = None,
) -> ExtractedDocument:
    """Extract structured data from an uploaded invoice/receipt/PO.

    Defaults to 100% Free Offline Local Parser ($0 cost). Optional free-tier
    Gemini/Groq keys are only used when provided and needed.
    """
    gemini_key = (gemini_api_key or os.getenv("GEMINI_API_KEY", "")).strip()
    groq_key = (groq_api_key or os.getenv("GROQ_API_KEY", "")).strip()
    ext = file_path.suffix.lower()

    # Image files: try optional Gemini Vision free tier, else return safe guidance
    if ext in {".png", ".jpg", ".jpeg"}:
        if gemini_key:
            ai_doc = _extract_image_with_gemini(file_path, gemini_key)
            if ai_doc is not None:
                return ai_doc
        doc = ExtractedDocument(engine_used="local_free_parser")
        doc.validation = validate_extracted_document(doc)
        doc.validation.warnings.append(
            "Image OCR requires an optional free GEMINI_API_KEY, or upload a searchable PDF/TXT for 100% offline parsing."
        )
        return doc

    # PDF / TXT: run 100% free deterministic local parser first
    raw_text = extract_text_from_file(file_path)
    local_doc = parse_document_text(raw_text, engine_name="local_free_parser")

    # Only call optional free Groq LLM if local confidence is low and key is provided
    if local_doc.validation.confidence_score < 0.7 and groq_key and raw_text:
        ai_doc = _extract_text_with_groq(raw_text, groq_key)
        if ai_doc is not None and ai_doc.validation.confidence_score >= local_doc.validation.confidence_score:
            return ai_doc

    return local_doc
