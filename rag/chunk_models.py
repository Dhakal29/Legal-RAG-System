"""
Structural Chunk Models (प्रकरण Strategy)
===========================================
Defines the Pydantic schema for individual paragraph-level chunks extracted
from Nepali Supreme Court verdicts.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class LegalChunk(BaseModel):
    """
    An atomic, paragraph-level chunk adhering to the प्रकरण (numbered paragraph) boundary.
    """
    chunk_id: str = Field(..., description="Unique chunk identifier, e.g. 'NKP-PDF-102994-PRAKARAN-9'")
    document_id: str = Field(..., description="Parent document identifier, e.g. 'NKP-PDF-102994'")
    source_url: str = Field(..., description="Original PDF or judgment URL")
    section_type: str = Field(..., description="'FACTS' (तथ्य), 'HOLDING' (ठहर), or 'HEADER'")
    prakaran_number: Optional[str] = Field(None, description="Numbered paragraph label, e.g. 'प्रकरण नं. ९' or '9'")
    content: str = Field(..., description="The complete text content of this paragraph chunk")
    char_count: int = Field(..., description="Length of content in characters")

    # Enriched Cross-Referencing Metadata
    decision_number: Optional[str] = Field(None, description="निर्णय नं.")
    case_type: Optional[str] = Field(None, description="मुद्दा (e.g., 'अंश चलन', 'कर्तव्य ज्यान')")
    case_number: Optional[str] = Field(None, description="मुद्दा नं. (e.g., '०८०-NF-००१३')")
    decision_date_bs: Optional[str] = Field(None, description="फैसला मिति B.S. (e.g., '२०८१/०९/०४')")
    year_bs: Optional[str] = Field(None, description="Normalized 4-digit B.S. year (e.g., '2081')")
    bench_type: Optional[str] = Field(None, description="इजलास (e.g., 'पूर्ण इजलास', 'संयुक्त इजलास')")
    judges: List[str] = Field(default_factory=list, description="माननीय न्यायाधीशहरूको नामावली")
    referenced_statutes: List[str] = Field(default_factory=list, description="Statutes and sections cited in this paragraph")
    referenced_precedents: List[str] = Field(default_factory=list, description="Precedents or Najirs cited")
    embedding: Optional[List[float]] = Field(None, description="Dense vector embedding of this chunk")
