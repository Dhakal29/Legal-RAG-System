"""
Error Taxonomy and Quality Inspection Models
=============================================
Defines standard error codes, severity levels, and validation report models
for Phase 2 Automated Error Detection & Observability.
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class ErrorSeverity(str, Enum):
    CRITICAL = "CRITICAL"    # Disqualifies document from RAG index without remediation
    WARNING  = "WARNING"     # Anomaly detected, auto-remediation attempted
    INFO     = "INFO"        # Minor observation or formatting discrepancy


class ErrorCode(str, Enum):
    # Category 1: OCR & LLM Recitation / Refusal Errors
    RECITATION_REFUSAL_BLOCK = "ERR_RECITATION_REFUSAL_BLOCK"
    EMPTY_OR_TRUNCATED_CONTENT = "ERR_EMPTY_OR_TRUNCATED_CONTENT"
    UNRESOLVED_FONT_GLYPHS = "ERR_UNRESOLVED_FONT_GLYPHS"
    EXCESSIVE_OCR_NOISE = "ERR_EXCESSIVE_OCR_NOISE"

    # Category 2: Numerical & Metadata Mismatches
    INVALID_BS_YEAR = "ERR_INVALID_BS_YEAR"
    INVALID_BS_MONTH = "ERR_INVALID_BS_MONTH"
    INVALID_BS_DAY = "ERR_INVALID_BS_DAY"
    MALFORMED_CASE_NUMBER = "ERR_MALFORMED_CASE_NUMBER"
    MISSING_DECISION_NUMBER = "ERR_MISSING_DECISION_NUMBER"

    # Category 3: Structural Parsing Failures
    MISSING_FACTS_SECTION = "ERR_MISSING_FACTS_SECTION"
    MISSING_HOLDING_SECTION = "ERR_MISSING_HOLDING_SECTION"
    MISSING_PARAGRAPHS = "ERR_MISSING_PARAGRAPHS"

    # Category 4: Legal Domain Edge Cases
    BENCH_JUDGE_COUNT_MISMATCH = "ERR_BENCH_JUDGE_COUNT_MISMATCH"
    LITIGANT_COLLISION = "ERR_LITIGANT_COLLISION"
    MISSING_STATUTES_CRIMINAL_CASE = "ERR_MISSING_STATUTES_CRIMINAL_CASE"
    EMPTY_LITIGANTS = "ERR_EMPTY_LITIGANTS"


class QualityViolation(BaseModel):
    """Specific error or warning detected in an extracted legal document."""
    error_code: ErrorCode
    severity: ErrorSeverity
    field: str
    message: str
    detected_value: Optional[Any] = None
    remediation_applied: Optional[str] = None
    is_resolved: bool = False


class QualityReport(BaseModel):
    """Comprehensive observability report for a single ingested case."""
    document_id: str
    source_url: str
    total_checks: int = 0
    passed_checks: int = 0
    health_score: float = Field(default=100.0, description="Quality Score from 0.0 to 100.0%")
    status: str = Field(default="PASSED", description="'PASSED', 'REMEDIATED', or 'QUARANTINED'")
    violations: List[QualityViolation] = Field(default_factory=list)
    remediation_summary: List[str] = Field(default_factory=list)
    evaluated_at_utc: str = ""
