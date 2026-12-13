"""100% Free, offline local parser for invoices, receipts, and purchase orders."""

import os
import re
from pathlib import Path
from typing import List, Optional, Tuple

from src.models import (
    DocumentType,
    ExtractedDocument,
    LineItem,
    ValidationSummary,
)

MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "10"))

CURRENCY_SYMBOLS = {
    "$": "USD",
    "USD": "USD",
    "EUR": "EUR",
    "€": "EUR",
    "GBP": "GBP",
    "£": "GBP",
    "INR": "INR",
    "₹": "INR",
    "RS.": "INR",
    "RS": "INR",
}


def extract_text_from_file(file_path: Path) -> str:
    """Extract raw text from a local .txt or .pdf file with page-limit guardrails."""
    ext = file_path.suffix.lower()
    if ext == ".txt":
        return file_path.read_text(encoding="utf-8", errors="replace")

    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError("pypdf is required to parse PDF files.") from exc

        reader = PdfReader(str(file_path))
        pages = reader.pages[:MAX_PDF_PAGES]
        return "\n".join((page.extract_text() or "") for page in pages).strip()

    # Image files (.png/.jpg/.jpeg) cannot be OCR'd without a Vision LLM or local OCR.
    return ""


def _parse_amount(raw: str) -> Optional[float]:
    cleaned = re.sub(r"[^\d.]", "", raw.replace(",", ""))
    if not cleaned:
        return None
    try:
        return round(float(cleaned), 2)
    except ValueError:
        return None


def _detect_currency(text: str) -> str:
    upper = text.upper()
    for token, code in CURRENCY_SYMBOLS.items():
        if token in upper:
            return code
    return "USD"


def _detect_doc_type(text: str) -> DocumentType:
    lower = text.lower()
    if "purchase order" in lower or re.search(r"\bpo[\s#-]*\d+", lower):
        return DocumentType.PURCHASE_ORDER
    if "receipt" in lower or "thank you for shopping" in lower:
        return DocumentType.RECEIPT
    if "invoice" in lower or "bill to" in lower:
        return DocumentType.INVOICE
    return DocumentType.UNKNOWN


def _extract_vendor(lines: List[str]) -> Optional[str]:
    skip_prefixes = ("invoice", "receipt", "purchase order", "bill to", "ship to", "date", "page ")
    for line in lines[:8]:
        stripped = line.strip()
        if not stripped or len(stripped) < 2:
            continue
        lower = stripped.lower()
        if any(lower.startswith(prefix) for prefix in skip_prefixes):
            continue
        if re.fullmatch(r"[\d\W]+", stripped):
            continue
        return stripped[:120]
    return None


def _extract_first(patterns: List[str], text: str) -> Optional[str]:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
        if match:
            return match.group(1).strip()
    return None


def _extract_line_items(lines: List[str]) -> List[LineItem]:
    """Parse common tabular line-item rows like:
    'Cloud Hosting Plan   2   $50.00   $100.00' or 'USB-C Cable x3  45.00'
    """
    items: List[LineItem] = []
    qty_price_total_re = re.compile(
        r"^(?P<desc>[A-Za-z0-9][A-Za-z0-9\s\-_/.(),&]{2,60}?)\s+"
        r"(?P<qty>\d+(?:\.\d+)?)\s+"
        r"[$€£₹]?(?P<unit>\d[\d,]*\.\d{2})\s+"
        r"[$€£₹]?(?P<total>\d[\d,]*\.\d{2})$"
    )
    simple_item_re = re.compile(
        r"^(?P<desc>[A-Za-z0-9][A-Za-z0-9\s\-_/.(),&]{2,60}?)\s{2,}"
        r"[$€£₹]?(?P<total>\d[\d,]*\.\d{2})$"
    )
    summary_keywords = ("subtotal", "sub-total", "tax", "vat", "gst", "total", "balance", "amount due")

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        lower = line.lower()
        if any(lower.startswith(k) for k in summary_keywords):
            continue

        m1 = qty_price_total_re.match(line)
        if m1:
            qty = float(m1.group("qty"))
            unit = _parse_amount(m1.group("unit")) or 0.0
            amt = _parse_amount(m1.group("total")) or round(qty * unit, 2)
            items.append(
                LineItem(
                    description=m1.group("desc").strip(),
                    quantity=qty,
                    unit_price=unit,
                    amount=amt,
                )
            )
            continue

        m2 = simple_item_re.match(line)
        if m2:
            amt = _parse_amount(m2.group("total")) or 0.0
            items.append(
                LineItem(
                    description=m2.group("desc").strip(),
                    quantity=1.0,
                    unit_price=amt,
                    amount=amt,
                )
            )

    return items


def validate_extracted_document(doc: ExtractedDocument) -> ValidationSummary:
    """Run deterministic financial math & completeness checks."""
    warnings: List[str] = []
    math_consistent = False

    if doc.total is None:
        warnings.append("Total amount could not be reliably detected.")
    if not doc.vendor_name:
        warnings.append("Vendor name was not detected.")
    if not doc.document_number:
        warnings.append("Document/Invoice number was not detected.")

    if doc.subtotal is not None and doc.total is not None:
        tax_val = doc.tax or 0.0
        expected = round(doc.subtotal + tax_val, 2)
        if abs(expected - doc.total) <= 0.05:
            math_consistent = True
        else:
            warnings.append(
                f"Subtotal ({doc.subtotal}) + Tax ({tax_val}) = {expected}, "
                f"which differs from Total ({doc.total})."
            )
    elif doc.line_items and doc.total is not None:
        items_sum = round(sum(item.amount for item in doc.line_items), 2)
        tax_val = doc.tax or 0.0
        if abs((items_sum + tax_val) - doc.total) <= 0.05:
            math_consistent = True

    signals = [
        doc.vendor_name is not None,
        doc.document_number is not None,
        doc.issue_date is not None,
        doc.total is not None,
        len(doc.line_items) > 0,
        math_consistent,
    ]
    confidence = round(sum(1 for s in signals if s) / len(signals), 2)

    return ValidationSummary(
        math_consistent=math_consistent,
        confidence_score=confidence,
        warnings=warnings,
    )


def parse_document_text(text: str, engine_name: str = "local_free_parser") -> ExtractedDocument:
    """Parse raw invoice/receipt/PO text into a structured ExtractedDocument."""
    lines = text.splitlines()

    doc_type = _detect_doc_type(text)
    currency = _detect_currency(text)
    vendor = _extract_vendor(lines)

    doc_number = _extract_first(
        [
            r"(?:Invoice|Receipt|PO|Purchase\s*Order)\s*(?:No\.?|Number|#|:)\s*[:#-]?\s*([A-Z0-9-]{3,30})",
            r"\b(?:INV|PO|REC)-\d{3,12}\b",
        ],
        text,
    )
    if not doc_number:
        m = re.search(r"\b((?:INV|PO|REC)-\d{3,12})\b", text, flags=re.IGNORECASE)
        if m:
            doc_number = m.group(1)

    issue_date = _extract_first(
        [
            r"(?:Invoice\s*Date|Issue\s*Date|Order\s*Date|Date)\s*[:#-]?\s*(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})",
        ],
        text,
    )
    due_date = _extract_first(
        [
            r"(?:Due\s*Date|Payment\s*Due)\s*[:#-]?\s*(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})",
        ],
        text,
    )

    subtotal_str = _extract_first(
        [r"(?:Sub\s*-?\s*total)\s*[:\-]?\s*[$€£₹]?\s*([\d,]+\.\d{2})"],
        text,
    )
    tax_str = _extract_first(
        [r"(?:Tax|VAT|GST|Sales\s*Tax)(?:\s*\([^)]+\))?\s*[:\-]?\s*[$€£₹]?\s*([\d,]+\.\d{2})"],
        text,
    )
    total_str = _extract_first(
        [
            r"(?:Grand\s*Total|Total\s*Due|Amount\s*Due|Balance\s*Due|^Total)\s*[:\-]?\s*[$€£₹]?\s*([\d,]+\.\d{2})",
        ],
        text,
    )

    line_items = _extract_line_items(lines)
    subtotal = _parse_amount(subtotal_str) if subtotal_str else None
    tax = _parse_amount(tax_str) if tax_str else None
    total = _parse_amount(total_str) if total_str else None

    if subtotal is None and line_items:
        subtotal = round(sum(item.amount for item in line_items), 2)

    doc = ExtractedDocument(
        document_type=doc_type,
        vendor_name=vendor,
        document_number=doc_number,
        issue_date=issue_date,
        due_date=due_date,
        currency=currency,
        subtotal=subtotal,
        tax=tax,
        total=total,
        line_items=line_items,
        engine_used=engine_name,
    )
    doc.validation = validate_extracted_document(doc)
    return doc
