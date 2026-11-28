"""
Automated Error Detection & Quality Validation Guardrail
=========================================================
Implements strict validation checks against extracted JSON case data:
1. OCR & Recitation Refusal Detection
2. Numerical & Temporal Integrity (Bikram Sambat rules, Case numbers)
3. Structural Completeness (तथ्य vs ठहर, प्रकरण संख्या)
4. Legal Domain Edge Cases (Bench vs Judge counts, Party collisions)
"""

import re
from typing import Dict, Any, List, Tuple
from ingest.validator import devanagari_to_arabic
from ingest.quality_models import (
    ErrorCode,
    ErrorSeverity,
    QualityViolation,
    QualityReport
)

# Common AI refusal phrases and recitation triggers
LLM_REFUSAL_PHRASES = [
    "i cannot",
    "i am unable to",
    "as an ai",
    "copyright",
    "recitation",
    "cannot reproduce",
    "verbatim reproduction",
    "म एक कृत्रिम बुद्धिमत्ता",
    "सहायकको रूपमा"
]

# Legacy font glyphs that indicate incomplete OCR cleanup
UNRESOLVED_GLYPH_PATTERNS = [
    r'ō¸', r'µ', r'Õ', r'ĉ', r'Á', r'ł', r'Æ', r'±', r'²', r'Ö'
]


class QualityValidator:
    """
    Automated Inspector that checks extracted documents for errors.
    """

    def inspect(self, doc_data: Dict[str, Any], raw_text: str = "") -> List[QualityViolation]:
        violations: List[QualityViolation] = []

        meta = doc_data.get("metadata", {})
        litigants = doc_data.get("litigants", {})
        legal_content = doc_data.get("legal_content", {})

        # -------------------------------------------------------------
        # 1. OCR Recitation & LLM Truncation Checks
        # -------------------------------------------------------------
        facts_summary = legal_content.get("facts_summary", "")
        holding_summary = legal_content.get("holding_summary", "")

        # Check for LLM refusal or blank content
        for sec_name, content in [("facts_summary", facts_summary), ("holding_summary", holding_summary)]:
            if not content or len(content.strip()) < 30:
                violations.append(QualityViolation(
                    error_code=ErrorCode.EMPTY_OR_TRUNCATED_CONTENT,
                    severity=ErrorSeverity.CRITICAL,
                    field=f"legal_content.{sec_name}",
                    message=f"{sec_name} is empty or under 30 characters.",
                    detected_value=content
                ))
            else:
                lower_text = content.lower()
                for phrase in LLM_REFUSAL_PHRASES:
                    if phrase in lower_text:
                        violations.append(QualityViolation(
                            error_code=ErrorCode.RECITATION_REFUSAL_BLOCK,
                            severity=ErrorSeverity.CRITICAL,
                            field=f"legal_content.{sec_name}",
                            message=f"LLM refusal/recitation block detected in {sec_name}.",
                            detected_value=phrase
                        ))
                        break

        # Check for unresolved font glyphs in summaries
        combined_text = facts_summary + " " + holding_summary
        found_glyphs = []
        for pat in UNRESOLVED_GLYPH_PATTERNS:
            if re.search(pat, combined_text):
                found_glyphs.append(pat)
        if found_glyphs:
            violations.append(QualityViolation(
                error_code=ErrorCode.UNRESOLVED_FONT_GLYPHS,
                severity=ErrorSeverity.WARNING,
                field="legal_content",
                message=f"Unresolved legacy font glyphs detected: {found_glyphs}",
                detected_value=found_glyphs
            ))

        # -------------------------------------------------------------
        # 2. Numerical & Temporal Integrity (B.S. Rules)
        # -------------------------------------------------------------
        decision_date = meta.get("decision_date_bs", "")
        if decision_date:
            date_digits = devanagari_to_arabic(decision_date)
            # Standard format: YYYY/MM/DD
            m = re.match(r'^(\d{4})/(\d{2})/(\d{2})$', date_digits)
            if m:
                year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
                if year < 2010 or year > 2090:
                    violations.append(QualityViolation(
                        error_code=ErrorCode.INVALID_BS_YEAR,
                        severity=ErrorSeverity.CRITICAL,
                        field="metadata.decision_date_bs",
                        message=f"B.S. Year {year} is out of realistic legal range (2010-2090 B.S.).",
                        detected_value=decision_date
                    ))
                if month < 1 or month > 12:
                    violations.append(QualityViolation(
                        error_code=ErrorCode.INVALID_BS_MONTH,
                        severity=ErrorSeverity.CRITICAL,
                        field="metadata.decision_date_bs",
                        message=f"B.S. Month {month} is impossible (must be 01-12).",
                        detected_value=decision_date
                    ))
                if day < 1 or day > 32:
                    violations.append(QualityViolation(
                        error_code=ErrorCode.INVALID_BS_DAY,
                        severity=ErrorSeverity.CRITICAL,
                        field="metadata.decision_date_bs",
                        message=f"B.S. Day {day} is impossible in Bikram Sambat (must be 01-32).",
                        detected_value=decision_date
                    ))
            else:
                violations.append(QualityViolation(
                    error_code=ErrorCode.INVALID_BS_YEAR,
                    severity=ErrorSeverity.WARNING,
                    field="metadata.decision_date_bs",
                    message="Decision date is not in standard YYYY/MM/DD format.",
                    detected_value=decision_date
                ))

        # Check Case Number format (e.g. ०८०-NF-००१३ or ०७४-CR-०१७१)
        case_no = meta.get("case_number", "")
        if case_no:
            if not re.search(r'[०-९0-9]{2,3}\s*[-–]\s*[A-Za-z]+\s*[-–]\s*[०-९0-9]{3,5}', case_no):
                violations.append(QualityViolation(
                    error_code=ErrorCode.MALFORMED_CASE_NUMBER,
                    severity=ErrorSeverity.WARNING,
                    field="metadata.case_number",
                    message=f"Case registration number '{case_no}' does not conform to court registry pattern.",
                    detected_value=case_no
                ))

        # Decision Number check
        dec_no = meta.get("decision_number", "")
        if not dec_no:
            violations.append(QualityViolation(
                error_code=ErrorCode.MISSING_DECISION_NUMBER,
                severity=ErrorSeverity.CRITICAL,
                field="metadata.decision_number",
                message="Decision Number (निर्णय नं.) is missing.",
                detected_value=None
            ))

        # -------------------------------------------------------------
        # 3. Structural Parsing Failures
        # -------------------------------------------------------------
        if raw_text and ("प्रकरण नं" in raw_text or "प्रकरण नं." in raw_text):
            # If the source text has paragraphs, check if our legal principles / holding found any
            holding = legal_content.get("holding_summary", "")
            principles = legal_content.get("legal_principles", [])
            has_prakaran = any("प्रकरण" in p for p in principles) or ("प्रकरण" in holding)
            if not has_prakaran:
                violations.append(QualityViolation(
                    error_code=ErrorCode.MISSING_PARAGRAPHS,
                    severity=ErrorSeverity.INFO,
                    field="legal_content.legal_principles",
                    message="Source document contains numbered paragraphs (प्रकरण), but none were captured.",
                    detected_value=None
                ))

        # -------------------------------------------------------------
        # 4. Legal Domain Edge Cases
        # -------------------------------------------------------------
        # Bench vs Judge count consistency
        bench_type = meta.get("bench_type", "")
        judges = meta.get("judges", [])
        if "संयुक्त" in bench_type and len(judges) != 2:
            violations.append(QualityViolation(
                error_code=ErrorCode.BENCH_JUDGE_COUNT_MISMATCH,
                severity=ErrorSeverity.WARNING,
                field="metadata.judges",
                message=f"संयुक्त इजलास (Division Bench) legally requires 2 judges, but {len(judges)} were extracted: {judges}",
                detected_value=len(judges)
            ))
        elif "पूर्ण" in bench_type and len(judges) < 3:
            violations.append(QualityViolation(
                error_code=ErrorCode.BENCH_JUDGE_COUNT_MISMATCH,
                severity=ErrorSeverity.WARNING,
                field="metadata.judges",
                message=f"पूर्ण इजलास (Full Bench) legally requires 3+ judges, but {len(judges)} were extracted: {judges}",
                detected_value=len(judges)
            ))

        # Litigant Collision (Party identity check)
        plaintiffs = litigants.get("petitioners_or_plaintiffs", [])
        defendants = litigants.get("defendants_or_respondents", [])

        if not plaintiffs and not defendants:
            violations.append(QualityViolation(
                error_code=ErrorCode.EMPTY_LITIGANTS,
                severity=ErrorSeverity.WARNING,
                field="litigants",
                message="Both petitioner and respondent party lists are empty.",
                detected_value=None
            ))
        elif plaintiffs and defendants and plaintiffs == defendants:
            violations.append(QualityViolation(
                error_code=ErrorCode.LITIGANT_COLLISION,
                severity=ErrorSeverity.CRITICAL,
                field="litigants",
                message="Litigant collision: Petitioners and Respondents extracted identical party strings.",
                detected_value=plaintiffs
            ))

        # Missing statutes in serious crimes
        case_type = meta.get("case_type") or ""
        statutes = legal_content.get("statutes_cited", [])
        if case_type and any(crime in case_type for crime in ["कर्तव्य ज्यान", "जबरजस्ती करणी", "भ्रष्टाचार", "लागु औषध"]):
            if not statutes:
                violations.append(QualityViolation(
                    error_code=ErrorCode.MISSING_STATUTES_CRIMINAL_CASE,
                    severity=ErrorSeverity.WARNING,
                    field="legal_content.statutes_cited",
                    message=f"Criminal case '{case_type}' requires statutory citations, but none were identified.",
                    detected_value=statutes
                ))

        return violations
