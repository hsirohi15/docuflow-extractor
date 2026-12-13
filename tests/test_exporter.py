"""Unit tests for accounting CSV export."""

import csv
import io

from src.exporter import to_csv_string
from src.local_parser import parse_document_text
from src.models import ExtractionResponse


def test_csv_export_flattens_line_items():
    raw = """Demo Co
INVOICE
Invoice Number: INV-101
Item One   2   $10.00   $20.00
Item Two   1   $5.00    $5.00
Subtotal: $25.00
Tax: $2.50
Grand Total: $27.50
"""
    doc = parse_document_text(raw)
    resp = ExtractionResponse(filename="inv101.txt", data=doc)
    csv_text = to_csv_string([resp])

    rows = list(csv.DictReader(io.StringIO(csv_text)))
    assert len(rows) == 2
    assert rows[0]["vendor_name"] == "Demo Co"
    assert rows[0]["item_description"] == "Item One"
    assert rows[0]["line_amount"] == "20.0"
    assert rows[1]["item_description"] == "Item Two"
    assert rows[1]["total"] == "27.5"
