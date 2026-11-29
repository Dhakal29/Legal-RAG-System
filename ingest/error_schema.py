"""
Ingestion Error Log & Inspection Schema
========================================
Defines formal schemas for:
1. IngestionErrorEntry: detailed record for each error event (type, severity,
   affected document, corrupted fields, root cause, remediation tier, HITL review flag).
2. IngestionErrorLog: top-level collection persisted as data/audit_logs/ingestion_error_log.json.
3. HumanReviewTicket: queue model for Human-in-the-Loop (HITL) review.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from ingest.quality_models import ErrorCode, ErrorSeverity


class IngestionErrorEntry(BaseModel):
    """
    Detailed error entry detailing error type, severity, affected document,
    corrupted fields, and the remediation path taken.
    """
    error_id: str = Field(..., description="Unique Error Identifier (e.g. 'ERR-20261129-001')")
    document_id: str = Field(..., description="Affected Document ID (e.g. 'NKP-PDF-102994')")
    source_url: str = Field(..., description="Source URL of the PDF / case")
    error_type: ErrorCode = Field(..., description="Categorized Error Code")
    severity: ErrorSeverity = Field(..., description="CRITICAL, WARNING, or INFO")
    affected_field: str = Field(..., description="JSON path of the missing/corrupted field")
    detected_value: Optional[Any] = Field(None, description="The malformed or missing value found")
    expected_pattern: Optional[str] = Field(None, description="Expected schema format or legal rule")
    root_cause_diagnosis: str = Field(..., description="Diagnostic explanation of why the failure occurred")
    remediation_tier: str = Field(
        ...,
        description="Tier 1 (Instant Heuristic/Regex), Tier 2 (Refactored LLM Queue), or Tier 3 (HITL Review)"
    )
    remediation_status: str = Field(
        ...,
        description="'RESOLVED', 'QUEUED_FOR_RETRY', or 'FLAGGED_FOR_HUMAN_REVIEW'"
    )
    remediation_action_taken: Optional[str] = Field(None, description="Specific repair action executed")
    requires_human_review: bool = Field(False, description="Flag for Human-in-the-Loop review queue")
    logged_at_utc: str = Field(..., description="Timestamp of error occurrence")


class HumanReviewTicket(BaseModel):
    """
    Ticket dispatched to the Human-in-the-Loop (HITL) review queue
    when automatic remediation cannot resolve critical errors.
    """
    ticket_id: str
    document_id: str
    source_url: str
    pdf_path: Optional[str] = None
    created_at_utc: str
    critical_errors: List[str]
    corrupted_fields: Dict[str, Any]
    review_instructions: str
    status: str = "PENDING_REVIEW"   # "PENDING_REVIEW", "IN_REVIEW", "RESOLVED"
    assigned_reviewer: Optional[str] = None
    resolution_notes: Optional[str] = None


class IngestionErrorLog(BaseModel):
    """
    Master collection exported directly to data/audit_logs/ingestion_error_log.json.
    """
    log_version: str = "2.0.0"
    last_updated_utc: str
    total_errors_recorded: int
    critical_unresolved_count: int
    warning_count: int
    remediated_count: int
    hitl_queue_count: int
    errors: List[IngestionErrorEntry]
