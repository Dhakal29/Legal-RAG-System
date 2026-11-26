"""
Legal Document End-to-End Ingestion Pipeline
==============================================
Orchestrates:
1. Ingestion: Scrapes legal judgment cases directly from https://nkp.gov.np
   and generates/saves local PDF documents in data/raw_pdfs/.
2. Resilient Chunked Extraction:
   - Defends against VLM/LLM recitation blocks using semantic chunking & fallback logic.
   - Extracts structured CaseMetadata, Litigants, and LegalContent (Facts vs Holding).
3. Numerical & Citation Validation:
   - Retains high fidelity for Bikram Sambat (B.S.) dates, registry codes, and statutory citations.
4. Schema Export:
   - Serializes extracted cases into clean, validated JSON according to CaseDocument schema.

Usage:
    python ingest/pipeline.py --limit 2
    python ingest/pipeline.py --limit 5
"""

import os
import sys
import json
import argparse
from pathlib import Path
from dotenv import load_dotenv

# Ensure local modules are importable
sys.path.insert(0, str(Path(__file__).parent.parent))

from ingest.schema import CaseDocument, CaseMetadata, Litigants, LegalContent, SourceTracking
from ingest.extractor import ResilientLegalExtractor
from ingest.pdf_generator import create_legal_pdf
from ingest.scraper import make_session, get_case_ids, scrape_case

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_PDFS_DIR = DATA_DIR / "raw_pdfs"
STRUCTURED_JSON_DIR = DATA_DIR / "structured_cases"
CASES_TEXT_DIR = DATA_DIR / "cases"


def run_pipeline(limit: int = 2):
    """
    Executes the entire ingestion, extraction, and validation pipeline.
    """
    load_dotenv(BASE_DIR / ".env")
    api_key = os.environ.get("GEMINI_API_KEY")

    RAW_PDFS_DIR.mkdir(parents=True, exist_ok=True)
    STRUCTURED_JSON_DIR.mkdir(parents=True, exist_ok=True)
    CASES_TEXT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("  NKP Legal Document Ingestion & Resilient Extraction Pipeline")
    print(f"  Target: Ingest and process {limit} document(s)")
    print(f"  Gemini API Configured: {'Yes' if api_key else 'No (using regex heuristics fallback)'}")
    print("=" * 70)

    extractor = ResilientLegalExtractor(api_key=api_key)

    session = make_session()
    case_ids = get_case_ids(session, limit)

    if not case_ids:
        print("[error] No cases found to ingest.")
        return

    processed_cases = []

    for idx, case_id in enumerate(case_ids, 1):
        print(f"\n[{idx}/{len(case_ids)}] Ingesting Case #{case_id}...")

        # 1. Scrape or load raw text
        txt_file = CASES_TEXT_DIR / f"case_{case_id}.txt"
        if txt_file.exists():
            print(f"  -> Using cached raw text: {txt_file.name}")
            with open(txt_file, "r", encoding="utf-8") as f:
                raw_text = f.read()
            title = raw_text.split("\n")[0].strip()
        else:
            print(f"  -> Fetching case from https://nkp.gov.np/full_detail/{case_id}")
            case_data = scrape_case(session, case_id)
            if not case_data:
                print(f"  ✗ Failed to scrape Case {case_id}, skipping.")
                continue
            raw_text = case_data["text"]
            title = case_data["title"]
            with open(txt_file, "w", encoding="utf-8") as f:
                f.write(raw_text)

        # 2. Ingest / Generate PDF document in data/raw_pdfs/
        pdf_path = RAW_PDFS_DIR / f"case_{case_id}.pdf"
        create_legal_pdf(case_id, title, raw_text, pdf_path)

        # 3. Resilient Extraction with Recitation Fallback & Cleanup
        print(f"  -> Running Hybrid Extraction (Regex + Resilient Gemini)...")
        source_url = f"https://nkp.gov.np/full_detail/{case_id}"
        doc_id = f"NKP-CASE-{case_id}"

        extracted_dict = extractor.parse_document(
            raw_text=raw_text,
            source_url=source_url,
            doc_id=doc_id
        )
        extracted_dict["source"]["raw_pdf_path"] = str(pdf_path)

        # 4. Validate against CaseDocument Pydantic Schema
        case_doc = CaseDocument(
            metadata=CaseMetadata(**extracted_dict["metadata"]),
            litigants=Litigants(**extracted_dict["litigants"]),
            legal_content=LegalContent(**extracted_dict["legal_content"]),
            source=SourceTracking(**extracted_dict["source"]),
            raw_text_char_count=extracted_dict["raw_text_char_count"]
        )

        # 5. Save structured JSON
        out_json_path = STRUCTURED_JSON_DIR / f"case_{case_id}_structured.json"
        with open(out_json_path, "w", encoding="utf-8") as f:
            f.write(case_doc.model_dump_json(indent=2))

        print(f"  ✓ Saved Structured JSON: {out_json_path.name}")
        processed_cases.append(case_doc)

    print("\n" + "=" * 70)
    print(f"✅ Pipeline Finished! Successfully processed {len(processed_cases)} document(s).")
    print("=" * 70)

    for doc in processed_cases:
        print(f"\nDocument ID: {doc.source.document_id}")
        print(f"  Case Title: {doc.metadata.case_type} (निर्णय नं. {doc.metadata.decision_number})")
        print(f"  Decision Date (B.S.): {doc.metadata.decision_date_bs}")
        print(f"  Bench & Judges: {doc.metadata.bench_type} | {', '.join(doc.metadata.judges)}")
        print(f"  Litigants (वादी): {doc.litigants.petitioners_or_plaintiffs[:1]}")
        print(f"  Litigants (प्रतिवादी): {doc.litigants.defendants_or_respondents[:1]}")
        print(f"  Statutes Cited ({len(doc.legal_content.statutes_cited)} found): {doc.legal_content.statutes_cited[:3]}")
        print(f"  Facts Summary snippet: {doc.legal_content.facts_summary[:120]}...")
        print(f"  Holding Summary snippet: {doc.legal_content.holding_summary[:120]}...")
        print(f"  Saved PDF: {doc.source.raw_pdf_path}")


def main():
    parser = argparse.ArgumentParser(description="Legal Document Ingestion and Extraction Pipeline")
    parser.add_argument("--limit", type=int, default=2, help="Number of documents to process (default: 2)")
    args = parser.parse_args()
    run_pipeline(limit=args.limit)


if __name__ == "__main__":
    main()
