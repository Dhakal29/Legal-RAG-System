"""
Automated Remediation Engine
=============================
Applies self-healing remediation routines when errors are detected:
1. Rescues recitation/refusal truncations with deterministic extractive fallback.
2. Repairs date formatting and normalizes Bikram Sambat strings.
3. Separates collided litigants using regex party markers.
4. Rescans raw text for missing statutory citations and paragraph precedents.
"""

import re
from typing import Dict, Any, List, Tuple
from ingest.validator import (
    normalize_bs_date,
    normalize_case_number,
    extract_statutory_citations
)
from ingest.ocr_cleaner import clean_pdf_ocr_text
from ingest.quality_models import (
    ErrorCode,
    QualityViolation
)


class AutoRemediationEngine:
    """
    Executes automated repair logic on flagged documents.
    """

    def remediate(self, doc_data: Dict[str, Any], raw_text: str, violations: List[QualityViolation]) -> Tuple[Dict[str, Any], List[str]]:
        remediation_notes = []

        meta = doc_data.setdefault("metadata", {})
        litigants = doc_data.setdefault("litigants", {})
        legal_content = doc_data.setdefault("legal_content", {})

        for v in violations:
            # ---------------------------------------------------------
            # 1. Remediate Recitation / Blank Summaries
            # ---------------------------------------------------------
            if v.error_code in (ErrorCode.RECITATION_REFUSAL_BLOCK, ErrorCode.EMPTY_OR_TRUNCATED_CONTENT):
                field_name = v.field.split(".")[-1]
                print(f"  [remediation] Triggering fallback extractive repair for {field_name}...")
                
                # Extract salient paragraphs deterministically from raw_text
                sentences = [s.strip() for s in re.split(r'[।\n]', raw_text) if len(s.strip()) > 40]
                if "facts" in field_name:
                    fallback_summary = " । ".join(sentences[5:10]) + " ।"
                else:
                    fallback_summary = " । ".join(sentences[-8:-3]) + " ।"

                legal_content[field_name] = fallback_summary
                v.is_resolved = True
                v.remediation_applied = f"Generated deterministic extractive summary ({len(fallback_summary)} chars)."
                remediation_notes.append(f"Auto-healed {field_name} via extractive fallback.")

            # ---------------------------------------------------------
            # 2. Remediate Date Formats
            # ---------------------------------------------------------
            elif v.error_code == ErrorCode.INVALID_BS_YEAR and "format" in v.message:
                current_date = meta.get("decision_date_bs", "")
                fixed_date = normalize_bs_date(current_date)
                if fixed_date != current_date:
                    meta["decision_date_bs"] = fixed_date
                    v.is_resolved = True
                    v.remediation_applied = f"Standardized date to '{fixed_date}'."
                    remediation_notes.append(f"Normalized decision date to {fixed_date}.")

            # ---------------------------------------------------------
            # 3. Remediate Litigant Collision
            # ---------------------------------------------------------
            elif v.error_code == ErrorCode.LITIGANT_COLLISION:
                print("  [remediation] Resolving party collision via strict regex delimiter partition...")
                plaintiffs = []
                defendants = []
                for line in raw_text[:3000].split("\n"):
                    line_s = line.strip()
                    if ("पुनरावेदक / वादी" in line_s or "वादी :" in line_s or "वादीः" in line_s):
                        clean_p = re.sub(r'^.*?(?:वादी|निवेदक)\s*[:ः]\s*', '', line_s)
                        if clean_p and clean_p not in plaintiffs:
                            plaintiffs.append(clean_p)
                    elif ("पुनरावेदक / प्रतिवादी" in line_s or "प्रतिवादी :" in line_s or "प्रतिवादीः" in line_s or "विपक्षी" in line_s):
                        clean_d = re.sub(r'^.*?(?:प्रतिवादी|विपक्षी)\s*[:ः]\s*', '', line_s)
                        if clean_d and clean_d not in defendants:
                            defendants.append(clean_d)

                if plaintiffs or defendants:
                    litigants["petitioners_or_plaintiffs"] = plaintiffs
                    litigants["defendants_or_respondents"] = defendants
                    v.is_resolved = True
                    v.remediation_applied = f"Separated collided litigants: {len(plaintiffs)} plaintiffs, {len(defendants)} defendants."
                    remediation_notes.append("Partitioned collided litigant parties.")

            # ---------------------------------------------------------
            # 4. Remediate Missing Statutes
            # ---------------------------------------------------------
            elif v.error_code == ErrorCode.MISSING_STATUTES_CRIMINAL_CASE:
                statutes = extract_statutory_citations(raw_text)
                if statutes:
                    legal_content["statutes_cited"] = statutes
                    v.is_resolved = True
                    v.remediation_applied = f"Recovered {len(statutes)} statutory citations from deep text scan."
                    remediation_notes.append(f"Extracted {len(statutes)} missing statute citations.")

            # ---------------------------------------------------------
            # 5. Remediate Font Artifacts
            # ---------------------------------------------------------
            elif v.error_code == ErrorCode.UNRESOLVED_FONT_GLYPHS:
                cleaned_facts = clean_pdf_ocr_text(legal_content.get("facts_summary", ""))
                cleaned_holding = clean_pdf_ocr_text(legal_content.get("holding_summary", ""))
                legal_content["facts_summary"] = cleaned_facts
                legal_content["holding_summary"] = cleaned_holding
                v.is_resolved = True
                v.remediation_applied = "Applied Devanagari font glyph normalizer to summaries."
                remediation_notes.append("Cleaned legacy font glyph artifacts from summaries.")

        return doc_data, remediation_notes
