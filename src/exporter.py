"""Export extracted financial documents to JSON and accounting-ready CSV."""

import csv
import io
from typing import List

from src.models import ExtractionResponse


def to_csv_string(responses: List[ExtractionResponse]) -> str:
    """Flatten one or more extracted documents into an accounting-ready CSV string."""
    output = io.StringIO()
    fieldnames = [
        "filename",
        "document_type",
        "vendor_name",
        "document_number",
        "issue_date",
        "due_date",
        "currency",
        "item_description",
        "quantity",
        "unit_price",
        "line_amount",
        "subtotal",
        "tax",
        "total",
        "math_consistent",
        "confidence_score",
        "engine_used",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()

    for resp in responses:
        doc = resp.data
        base_row = {
            "filename": resp.filename,
            "document_type": doc.document_type.value,
            "vendor_name": doc.vendor_name or "",
            "document_number": doc.document_number or "",
            "issue_date": doc.issue_date or "",
            "due_date": doc.due_date or "",
            "currency": doc.currency,
            "subtotal": doc.subtotal if doc.subtotal is not None else "",
            "tax": doc.tax if doc.tax is not None else "",
            "total": doc.total if doc.total is not None else "",
            "math_consistent": doc.validation.math_consistent,
            "confidence_score": doc.validation.confidence_score,
            "engine_used": doc.engine_used,
        }

        if not doc.line_items:
            writer.writerow(
                {
                    **base_row,
                    "item_description": "",
                    "quantity": "",
                    "unit_price": "",
                    "line_amount": "",
                }
            )
            continue

        for item in doc.line_items:
            writer.writerow(
                {
                    **base_row,
                    "item_description": item.description,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                    "line_amount": item.amount,
                }
            )

    return output.getvalue()
