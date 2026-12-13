"""Unit tests for the 100% free local invoice/receipt/PO parser."""

from src.local_parser import parse_document_text
from src.models import DocumentType


SAMPLE_INVOICE = """Acme Cloud Infrastructure Ltd.
INVOICE
Invoice Number: INV-2026-1042
Invoice Date: 2026-11-01
Due Date: 2026-12-01

Managed Kubernetes Cluster   2   $150.00   $300.00
Automated Backup Storage     1   $45.00    $45.00

Subtotal: $345.00
Tax (10%): $34.50
Grand Total: $379.50
"""

SAMPLE_PO = """Apex Industrial Supplies
Purchase Order
PO Number: PO-7721
Order Date: 2026-11-20

Safety Gloves Pack   10   $12.00   $120.00
Subtotal: $120.00
VAT: $21.60
Total Due: $141.60
"""


def test_parse_invoice_fields_and_math():
    doc = parse_document_text(SAMPLE_INVOICE)
    assert doc.document_type == DocumentType.INVOICE
    assert doc.vendor_name == "Acme Cloud Infrastructure Ltd."
    assert doc.document_number == "INV-2026-1042"
    assert doc.issue_date == "2026-11-01"
    assert doc.due_date == "2026-12-01"
    assert doc.currency == "USD"
    assert doc.subtotal == 345.00
    assert doc.tax == 34.50
    assert doc.total == 379.50
    assert len(doc.line_items) == 2
    assert doc.validation.math_consistent is True
    assert doc.validation.confidence_score == 1.0


def test_parse_purchase_order():
    doc = parse_document_text(SAMPLE_PO)
    assert doc.document_type == DocumentType.PURCHASE_ORDER
    assert doc.document_number == "PO-7721"
    assert doc.total == 141.60
    assert doc.validation.math_consistent is True


def test_detects_math_mismatch_warning():
    bad_invoice = """Test Vendor
INVOICE
Invoice Number: INV-999
Subtotal: $100.00
Tax: $10.00
Grand Total: $999.00
"""
    doc = parse_document_text(bad_invoice)
    assert doc.validation.math_consistent is False
    assert any("differs from Total" in w for w in doc.validation.warnings)
