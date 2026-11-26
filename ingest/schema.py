"""
Legal Document Data Schema & Extraction Models
================================================
Defines Pydantic schemas representing the structured data extracted from
Nepali Supreme Court judgments published on Nepal Kanoon Patrika (NKP).

Includes:
- CaseMetadata: Case Details & Type, Decision Date (B.S.), Bench & Judges
- Litigants: Parties (Plaintiff/Petitioner vs Defendant/Respondent)
- LegalContent: Facts (तथ्य) vs Holding/Rationale (ठहर / ठहरका आधार)
- SourceTracking: Source URL, Document ID, and extraction provenance
- Complete CaseDocument schema combining all parts
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class CaseMetadata(BaseModel):
    """
    Metadata about the case, court, bench, and decision.
    """
    decision_number: Optional[str] = Field(
        default=None,
        description="निर्णय नं. e.g. '११५२०' or '11520'"
    )
    case_type: Optional[str] = Field(
        default=None,
        description="मुद्दा / रिट निवेदन e.g. 'जबरजस्ती करणी' or 'गोली हानी मारेको कर्तव्य ज्यान'"
    )
    case_number: Optional[str] = Field(
        default=None,
        description="मुद्दा नं. / दर्ता नं. e.g. '०७४-CR-०१७१'"
    )
    decision_date_bs: Optional[str] = Field(
        default=None,
        description="फैसला मिति (B.S.) e.g. '२०८१/०१/०४' or '2081/01/04'"
    )
    court_name: Optional[str] = Field(
        default="सर्वोच्च अदालत",
        description="Court name e.g. 'सर्वोच्च अदालत' (Supreme Court)"
    )
    bench_type: Optional[str] = Field(
        default=None,
        description="इजलास type e.g. 'संयुक्त इजलास' (Division Bench), 'पूर्ण इजलास' (Full Bench)"
    )
    judges: List[str] = Field(
        default_factory=list,
        description="माननीय न्यायाधीशहरूको नामावली e.g. ['श्री विनोद शर्मा', 'श्री महेश शर्मा पौडेल']"
    )
    nkp_year: Optional[str] = Field(
        default=None,
        description="नेकाप प्रकाशित साल e.g. '२०८२'"
    )
    nkp_month: Optional[str] = Field(
        default=None,
        description="नेकाप प्रकाशित महिना e.g. 'चैत्र'"
    )
    nkp_volume: Optional[str] = Field(
        default=None,
        description="नेकाप भाग e.g. '६७'"
    )
    nkp_issue: Optional[str] = Field(
        default=None,
        description="नेकाप अंक e.g. '१२'"
    )


class Litigants(BaseModel):
    """
    Litigant parties in the case (Plaintiff/Petitioner vs Defendant/Respondent).
    """
    petitioners_or_plaintiffs: List[str] = Field(
        default_factory=list,
        description="वादी / निवेदक (Plaintiffs / Petitioners) name and description"
    )
    defendants_or_respondents: List[str] = Field(
        default_factory=list,
        description="प्रतिवादी / विपक्षी (Defendants / Respondents) name and description"
    )
    appellants: List[str] = Field(
        default_factory=list,
        description="पुनरावेदक (Appellants), if applicable"
    )
    advocates: Dict[str, List[str]] = Field(
        default_factory=lambda: {"plaintiff_advocates": [], "defense_advocates": []},
        description="बहस पैरवी गर्ने विद्वान् कानून व्यवसायीहरू"
    )


class LegalContent(BaseModel):
    """
    Core substantive legal contents: Facts vs. Holding / Rationale.
    """
    facts_summary: str = Field(
        default="",
        description="तथ्य (Facts) synopsis / summary extracted from the judgment"
    )
    holding_summary: str = Field(
        default="",
        description="ठहर / ठहरका आधार (Holding & Rationale) - the legal conclusion and judgment"
    )
    legal_principles: List[str] = Field(
        default_factory=list,
        description="नजिर तथा प्रतिपादित कानूनी सिद्धान्तहरू (Legal principles or precedents cited)"
    )
    statutes_cited: List[str] = Field(
        default_factory=list,
        description="सम्बद्ध ऐन, कानून तथा दफाहरू (Relevant statutes and sections cited)"
    )


class SourceTracking(BaseModel):
    """
    Tracking information and provenance for the ingested document.
    """
    document_id: str = Field(
        ...,
        description="Unique Document Identifier (e.g. 'NKP-CASE-10616')"
    )
    source_url: str = Field(
        ...,
        description="Original source URL on https://nkp.gov.np"
    )
    raw_pdf_path: Optional[str] = Field(
        default=None,
        description="Path to stored raw PDF document if available"
    )
    extraction_method: str = Field(
        default="hybrid_regex_gemini",
        description="Extraction pipeline: 'hybrid_regex_gemini' or 'regex_fallback'"
    )
    ingested_at_utc: str = Field(
        ...,
        description="ISO 8601 UTC timestamp of ingestion"
    )
    validation_status: str = Field(
        default="valid",
        description="Quality and fidelity check result: 'valid', 'cleaned', or 'review_needed'"
    )


class CaseDocument(BaseModel):
    """
    Complete Clean Structured Schema for an Ingested Legal Case Document.
    """
    metadata: CaseMetadata
    litigants: Litigants
    legal_content: LegalContent
    source: SourceTracking
    raw_text_char_count: int = 0
    extraction_notes: List[str] = Field(default_factory=list)
