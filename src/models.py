"""Pydantic schemas for structured invoice, receipt, and purchase-order extraction."""

from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    INVOICE = "invoice"
    RECEIPT = "receipt"
    PURCHASE_ORDER = "purchase_order"
    UNKNOWN = "unknown"


class LineItem(BaseModel):
    description: str = Field(..., description="Item or service description")
    quantity: float = Field(default=1.0, ge=0)
    unit_price: float = Field(default=0.0, ge=0)
    amount: float = Field(default=0.0, ge=0)


class ValidationSummary(BaseModel):
    math_consistent: bool = Field(
        default=False,
        description="Whether subtotal + tax matches total within rounding tolerance.",
    )
    confidence_score: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Heuristic extraction confidence (0-1)."
    )
    warnings: List[str] = Field(default_factory=list)


class ExtractedDocument(BaseModel):
    document_type: DocumentType = DocumentType.UNKNOWN
    vendor_name: Optional[str] = None
    document_number: Optional[str] = None
    issue_date: Optional[str] = None
    due_date: Optional[str] = None
    currency: str = "USD"
    subtotal: Optional[float] = None
    tax: Optional[float] = None
    total: Optional[float] = None
    line_items: List[LineItem] = Field(default_factory=list)
    engine_used: str = "local_free_parser"
    validation: ValidationSummary = Field(default_factory=ValidationSummary)


class ExtractionResponse(BaseModel):
    filename: str
    ephemeral_deleted: bool = True
    verification_notice: str = (
        "Automated extraction output. Please verify all figures, taxes, and vendor "
        "details before accounting, tax, or business use."
    )
    data: ExtractedDocument


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class JobRecord(BaseModel):
    job_id: str
    status: JobStatus
    filename: str
    result: Optional[ExtractionResponse] = None
    error: Optional[str] = None
