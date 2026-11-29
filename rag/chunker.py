"""
Paragraph-Level Structural Chunker (प्रकरण Strategy)
======================================================
Splits Nepali legal judgment documents along natural structural boundaries:
1. Identifies and isolates individual numbered paragraphs (प्रकरण नं. X or § X).
2. Distinguishes between Case Header, तथ्य खण्ड (Facts), and ठहर खण्ड (Holding).
3. Enriches each chunk with document metadata, cited statutes, and precedents.
"""

import re
from typing import List, Dict, Any, Optional
from pathlib import Path
import json

from rag.chunk_models import LegalChunk
from ingest.validator import (
    extract_statutory_citations,
    devanagari_to_arabic
)
from ingest.ocr_cleaner import clean_pdf_ocr_text


class LegalParagraphChunker:
    """
    Structural chunker that respects individual प्रकरण boundaries alongside metadata tags.
    """

    def chunk_document(self, raw_text: str, metadata_dict: Dict[str, Any], doc_id: str, source_url: str) -> List[LegalChunk]:
        """
        Chunks the document into discrete paragraph units with metadata tags.
        """
        clean_text = clean_pdf_ocr_text(raw_text)
        chunks: List[LegalChunk] = []

        # Extract parent metadata attributes
        meta = metadata_dict.get("metadata", {})
        decision_no = meta.get("decision_number")
        case_type = meta.get("case_type")
        case_no = meta.get("case_number")
        date_bs = meta.get("decision_date_bs")
        bench = meta.get("bench_type")
        judges = meta.get("judges", [])

        # Normalize year for filtering (e.g. '2081')
        year_bs = None
        if date_bs:
            arabic_date = devanagari_to_arabic(date_bs)
            m_yr = re.match(r'^(\d{4})', arabic_date)
            if m_yr:
                year_bs = m_yr.group(1)

        # Step 1: Partition text into Header, Facts (तथ्य), and Holding (ठहर)
        header_text, facts_text, holding_text = self._partition_sections(clean_text)

        # Step 2: Create Header / Summary Chunk
        if header_text and len(header_text.strip()) > 50:
            statutes = extract_statutory_citations(header_text)
            chunks.append(LegalChunk(
                chunk_id=f"{doc_id}-HEADER",
                document_id=doc_id,
                source_url=source_url,
                section_type="HEADER",
                prakaran_number=None,
                content=header_text.strip(),
                char_count=len(header_text.strip()),
                decision_number=decision_number(decision_no),
                case_type=case_type,
                case_number=case_no,
                decision_date_bs=date_bs,
                year_bs=year_bs,
                bench_type=bench,
                judges=judges,
                referenced_statutes=statutes,
                referenced_precedents=[]
            ))

        # Step 3: Chunk Facts section (तथ्य खण्ड) by logical paragraphs
        fact_paragraphs = self._split_by_paragraphs(facts_text)
        for idx, p_text in enumerate(fact_paragraphs, 1):
            if len(p_text.strip()) < 40:
                continue
            statutes = extract_statutory_citations(p_text)
            chunks.append(LegalChunk(
                chunk_id=f"{doc_id}-FACTS-{idx}",
                document_id=doc_id,
                source_url=source_url,
                section_type="FACTS",
                prakaran_number=f"तथ्य-{idx}",
                content=p_text.strip(),
                char_count=len(p_text.strip()),
                decision_number=decision_number(decision_no),
                case_type=case_type,
                case_number=case_no,
                decision_date_bs=date_bs,
                year_bs=year_bs,
                bench_type=bench,
                judges=judges,
                referenced_statutes=statutes,
                referenced_precedents=self._extract_precedent_citations(p_text)
            ))

        # Step 4: Chunk Holding section (ठहर खण्ड) by explicit प्रकरण boundaries
        holding_chunks = self._chunk_holding_by_prakaran(holding_text, doc_id, source_url, meta, year_bs)
        chunks.extend(holding_chunks)

        print(f"[chunker] Generated {len(chunks)} structural chunks for `{doc_id}` ({len(holding_chunks)} holding chunks).")
        return chunks

    def _partition_sections(self, text: str) -> (str, str, str):
        """Splits full judgment into Header, Facts, and Holding."""
        fact_idx = -1
        for marker in ["तथ्य खण्ड", "तथ्य यस प्रकार छ", "मिसिल संलग्न तथ्य", "तथ्य :"]:
            pos = text.find(marker)
            if pos != -1:
                fact_idx = pos
                break

        holding_idx = -1
        for marker in ["ठहर खण्ड", "यस अदालतको ठहर", "निर्णयतर्फ विचार गर्दा", "इजलासको ठहर"]:
            pos = text.find(marker)
            if pos != -1:
                holding_idx = pos
                break

        if fact_idx != -1 and holding_idx != -1 and holding_idx > fact_idx:
            header = text[:fact_idx]
            facts = text[fact_idx:holding_idx]
            holding = text[holding_idx:]
        elif holding_idx != -1:
            header = text[:min(1200, holding_idx)]
            facts = text[min(1200, holding_idx):holding_idx]
            holding = text[holding_idx:]
        else:
            mid = len(text) // 2
            header = text[:min(1000, len(text))]
            facts = text[min(1000, len(text)):mid]
            holding = text[mid:]

        return header, facts, holding

    def _chunk_holding_by_prakaran(self, holding_text: str, doc_id: str, source_url: str, meta: Dict[str, Any], year_bs: Optional[str]) -> List[LegalChunk]:
        """
        Splits legal holding specifically by प्रकरण boundaries (e.g. '(प्रकरण नं. १)' or '§ १').
        Falls back to double newline logical paragraphs if explicit markers aren't present.
        """
        chunks: List[LegalChunk] = []

        # Regex finding numbered paragraphs: (प्रकरण नं. X) or (§ X) or (प्रकरण X)
        pattern = r'(?:\((?:प्रकरण\s*नं\.?|प्रकरण)\s*([०-९0-9]+)\)|§\s*([०-९0-9]+))'
        matches = list(re.finditer(pattern, holding_text))

        if matches:
            # We have explicit paragraph anchors!
            prev_end = 0
            for idx, m in enumerate(matches):
                prakaran_num = m.group(1) or m.group(2)
                # Next boundary or end of text
                next_start = matches[idx + 1].start() if idx + 1 < len(matches) else len(holding_text)
                p_body = holding_text[m.start():next_start].strip()

                if len(p_body) > 30:
                    statutes = extract_statutory_citations(p_body)
                    chunks.append(LegalChunk(
                        chunk_id=f"{doc_id}-PRAKARAN-{prakaran_num}",
                        document_id=doc_id,
                        source_url=source_url,
                        section_type="HOLDING",
                        prakaran_number=f"प्रकरण नं. {prakaran_num}",
                        content=p_body,
                        char_count=len(p_body),
                        decision_number=meta.get("decision_number"),
                        case_type=meta.get("case_type"),
                        case_number=meta.get("case_number"),
                        decision_date_bs=meta.get("decision_date_bs"),
                        year_bs=year_bs,
                        bench_type=meta.get("bench_type"),
                        judges=meta.get("judges", []),
                        referenced_statutes=statutes,
                        referenced_precedents=self._extract_precedent_citations(p_body)
                    ))
        else:
            # Fallback to logical paragraph splits
            paragraphs = self._split_by_paragraphs(holding_text)
            for idx, p_text in enumerate(paragraphs, 1):
                if len(p_text.strip()) < 50:
                    continue
                statutes = extract_statutory_citations(p_text)
                chunks.append(LegalChunk(
                    chunk_id=f"{doc_id}-HOLDING-PARA-{idx}",
                    document_id=doc_id,
                    source_url=source_url,
                    section_type="HOLDING",
                    prakaran_number=f"ठहर-अनुच्छेद-{idx}",
                    content=p_text.strip(),
                    char_count=len(p_text.strip()),
                    decision_number=meta.get("decision_number"),
                    case_type=meta.get("case_type"),
                    case_number=meta.get("case_number"),
                    decision_date_bs=meta.get("decision_date_bs"),
                    year_bs=year_bs,
                    bench_type=meta.get("bench_type"),
                    judges=meta.get("judges", []),
                    referenced_statutes=statutes,
                    referenced_precedents=self._extract_precedent_citations(p_text)
                ))

        return chunks

    def _split_by_paragraphs(self, text: str) -> List[str]:
        """Splits narrative into clean paragraphs of at least 80 chars."""
        raw_paras = re.split(r'\n\s*\n', text)
        result = []
        buf = ""
        for p in raw_paras:
            p_clean = p.strip()
            if not p_clean:
                continue
            if len(buf) + len(p_clean) < 400:
                buf = (buf + "\n" + p_clean).strip()
            else:
                if buf:
                    result.append(buf)
                buf = p_clean
        if buf:
            result.append(buf)
        return result

    def _extract_precedent_citations(self, text: str) -> List[str]:
        """Extracts cited precedents / Najirs (e.g. 'नेकाप २०७०, अंक ५, निर्णय नं. ८९९२')."""
        precedents = []
        matches = re.finditer(r'(नेकाप\s*[०-९0-9]{4}[^\n।]+?(?:निर्णय\s*नं\.?\s*[०-९0-9]+|पृष्ठ\s*[०-९0-9]+))', text)
        for m in matches:
            cand = m.group(1).strip()
            if len(cand) < 80 and cand not in precedents:
                precedents.append(cand)
        return precedents


def decision_number(val: Optional[str]) -> Optional[str]:
    return val if val else None
