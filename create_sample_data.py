"""Generates 100% synthetic, copyright-free sample invoices and receipts for testing."""

from pathlib import Path

SAMPLE_DIR = Path("sample_data")

SAMPLE_INVOICE = """Acme Cloud Infrastructure Ltd.
120 Market Street, Suite 400
INVOICE
Invoice Number: INV-2026-1042
Invoice Date: 2026-11-01
Due Date: 2026-12-01
Bill To: Northwind Demo Corp

Managed Kubernetes Cluster   2   $150.00   $300.00
Automated Backup Storage     1   $45.00    $45.00

Subtotal: $345.00
Tax (10%): $34.50
Grand Total: $379.50
"""

SAMPLE_RECEIPT = """FreshRoast Coffee & Bakery
Receipt #: REC-88412
Date: 2026-11-14

Artisan Espresso   2   $4.50   $9.00
Almond Croissant   1   $5.00   $5.00

Subtotal: $14.00
Tax: $1.12
Total: $15.12
Thank you for shopping with us!
"""

SAMPLE_PO = """Apex Industrial Supplies
Purchase Order
PO Number: PO-7721
Order Date: 2026-11-20

Safety Gloves Pack      10   $12.00   $120.00
Laser Distance Meter     1   $80.00    $80.00

Subtotal: $200.00
VAT: $36.00
Total Due: $236.00
"""


def generate_samples() -> None:
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    (SAMPLE_DIR / "sample_invoice.txt").write_text(SAMPLE_INVOICE, encoding="utf-8")
    (SAMPLE_DIR / "sample_receipt.txt").write_text(SAMPLE_RECEIPT, encoding="utf-8")
    (SAMPLE_DIR / "sample_purchase_order.txt").write_text(SAMPLE_PO, encoding="utf-8")
    print(f"Generated 3 synthetic sample documents in {SAMPLE_DIR}/")


if __name__ == "__main__":
    generate_samples()
