"""
Audit CSV PDF Processor & Ingestion Script
===========================================
Ingests and parses target PDFs directly using the audit CSV:
/Users/bibekdhakal/Documents/LegalRAGsystem/data/nkp_pdf_audit_2026-11-27.csv

Workflow:
1. Reads the CSV and identifies working PDF URLs from the Supreme Court portal.
2. Selects any 2 target PDFs (defaults to the first 2 available: 102994.pdf & 104566.pdf).
3. Downloads the PDFs into data/raw_pdfs/ if not already cached.
4. Extracts case text using pypdf with OCR / font noise cleaning.
5. Processes cases through the hybrid extraction pipeline (Regex + Resilient Gemini).
6. Outputs clean structured JSON files adhering to CaseDocument schema.

Usage:
    python ingest/process_audit_pdfs.py --count 2
"""

import os
import sys
import csv
import argparse
import urllib.request
from pathlib import Path
import pypdf
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BASE_DIR))

from ingest.ocr_cleaner import clean_pdf_ocr_text
from ingest.extractor import ResilientLegalExtractor
from ingest.schema import CaseDocument, CaseMetadata, Litigants, LegalContent, SourceTracking

CSV_PATH = BASE_DIR / "data" / "nkp_pdf_audit_2026-11-27.csv"
RAW_PDFS_DIR = BASE_DIR / "data" / "raw_pdfs"
STRUCTURED_CASES_DIR = BASE_DIR / "data" / "structured_cases"


def load_audit_csv_records(csv_path: Path) -> list:
    """Reads the audit CSV and returns valid records with working URLs."""
    records = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("supremecourt_status") == "200" and row.get("working_url"):
                records.append(row)
    # print(f"[info] Loaded {len(records)} valid records from audit CSV: {csv_path.name}")
    # print("Record preview",records[:2])
    return records


def download_pdf(url: str, dest_path: Path):
    """Downloads PDF from the working Supreme Court URL with appropriate user agent."""
    if dest_path.exists() and dest_path.stat().st_size > 50000:
        print(f"  [cache] PDF already downloaded: {dest_path.name} ({dest_path.stat().st_size / 1024 / 1024:.2f} MB)")
        return
    print(f"  [download] Fetching {url} -> {dest_path.name}...")
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=90) as resp, open(dest_path, "wb") as f:
        data = resp.read()
        f.write(data)
    print(f"  ✓ Saved {dest_path.name} ({len(data) / 1024 / 1024:.2f} MB)")


def extract_first_case_from_pdf(pdf_path: Path, start_page: int = 12, max_pages: int = 15) -> str:
    """
    Extracts text for the leading case from an NKP journal volume PDF.
    Applies font artifact and OCR noise cleaning.
    """
    print(f"\n\n\n\n\n  [extract] Reading PDF: {pdf_path.name} (pages {start_page + 1} to {start_page + max_pages})...")
    reader = pypdf.PdfReader(str(pdf_path))
    total_pages = len(reader.pages)
    extracted = []

    end_page = min(total_pages, start_page + max_pages)
    for p in range(start_page, end_page):
        page_text = reader.pages[p].extract_text() or ""
        cleaned_page = clean_pdf_ocr_text(page_text)
        extracted.append(cleaned_page)

    full_text = "\n\n".join(extracted)
    # print(f" \n\n\n****\n\n\n ✓ Extracted {len(full_text):,} characters of cleaned text from PDF.\n\n\n****\n\n{full_text}")
    return full_text


def process_audit_pdfs(count: int = 2):
    load_dotenv(BASE_DIR / ".env")
    api_key = os.environ.get("GEMINI_API_KEY")

    RAW_PDFS_DIR.mkdir(parents=True, exist_ok=True)
    STRUCTURED_CASES_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 75)
    print("  NKP Audit CSV -> 2 Target PDFs Ingestion & Extraction Pipeline")
    print(f"  Target: {count} PDF documents from audit CSV")
    print("=" * 75)

    records = load_audit_csv_records(CSV_PATH)
    if not records:
        print("[error] No valid records found in audit CSV.")
        return

    selected = records[:count]
    extractor = ResilientLegalExtractor(api_key=api_key)

    processed_docs = []

    for idx, rec in enumerate(selected, 1):
        file_id = rec["file_id"]
        working_url = rec["working_url"]
        broken_url = rec.get("broken_url_on_page", "")
        year_bs = rec.get("year_bs", "")
        month_np = rec.get("month_np", "")
        part = rec.get("part", "")
        issue = rec.get("issue", "")

        print(f"\n\n\n[{idx}/{count}] Processing File ID {file_id} (नेकाप {year_bs} {month_np}, भाग {part}, अंक {issue})...")

        # 1. Download official PDF
        pdf_filename = f"{file_id}.pdf"
        pdf_path = RAW_PDFS_DIR / pdf_filename
        download_pdf(working_url, pdf_path)

        # 2. Extract leading case text from the PDF
        # Case 1 in 102994 begins at page 15; in 104566 begins at page 13
        start_p = 14 if file_id == "102994" else 12
        raw_case_text = extract_first_case_from_pdf(pdf_path, start_page=start_p, max_pages=12)
        print(f"  -> Extracted {len(raw_case_text):,} characters of cleaned case text from PDF.")

        # 3. Hybrid structure extraction (Regex + Chunked Gemini)
        doc_id = f"NKP-PDF-{file_id}"
        extracted_dict = extractor.parse_document(
            raw_text=raw_case_text,
            source_url=broken_url or working_url,
            doc_id=doc_id
        )

        # Populate catalogue metadata from CSV if not in extracted body
        meta = extracted_dict["metadata"]
        if not meta.get("nkp_year"):
            meta["nkp_year"] = year_bs
        if not meta.get("nkp_month"):
            meta["nkp_month"] = month_np
        if not meta.get("nkp_volume"):
            meta["nkp_volume"] = part
        if not meta.get("nkp_issue"):
            meta["nkp_issue"] = issue

        extracted_dict["source"]["raw_pdf_path"] = str(pdf_path)

        # 4. Construct Pydantic CaseDocument
        case_doc = CaseDocument(
            metadata=CaseMetadata(**meta),
            litigants=Litigants(**extracted_dict["litigants"]),
            legal_content=LegalContent(**extracted_dict["legal_content"]),
            source=SourceTracking(**extracted_dict["source"]),
            raw_text_char_count=extracted_dict["raw_text_char_count"]
        )

        # 5. Save structured JSON
        out_json = STRUCTURED_CASES_DIR / f"case_pdf_{file_id}_structured.json"
        with open(out_json, "w", encoding="utf-8") as f:
            f.write(case_doc.model_dump_json(indent=2))

        print(f"  ✓ Saved Structured JSON: {out_json.name}")
        processed_docs.append(case_doc)

    print("\n" + "=" * 75)
    print(f"✅ Completed Ingestion & Extraction for {len(processed_docs)} PDF Documents!")
    print("=" * 75)

    for doc in processed_docs:
        print(f"\nDocument ID: {doc.source.document_id}")
        print(f"  Case Title: {doc.metadata.case_type} (निर्णय नं. {doc.metadata.decision_number or 'N/A'})")
        print(f"  Case Number: {doc.metadata.case_number or 'N/A'}")
        print(f"  Decision Date (B.S.): {doc.metadata.decision_date_bs or 'N/A'}")
        print(f"  Bench & Judges: {doc.metadata.bench_type} | {', '.join(doc.metadata.judges)}")
        print(f"  Litigants (वादी): {doc.litigants.petitioners_or_plaintiffs[:1]}")
        print(f"  Litigants (प्रतिवादी): {doc.litigants.defendants_or_respondents[:1]}")
        print(f"  Statutes Cited ({len(doc.legal_content.statutes_cited)} found): {doc.legal_content.statutes_cited[:3]}")
        print(f"  Facts Summary snippet: {doc.legal_content.facts_summary[:130]}...")
        print(f"  Holding Summary snippet: {doc.legal_content.holding_summary[:130]}...")
        print(f"  PDF Source Path: {doc.source.raw_pdf_path}")


def main():
    parser = argparse.ArgumentParser(description="Process target PDFs from audit CSV")
    parser.add_argument("--count", type=int, default=2, help="Number of PDFs to process (default: 2)")
    args = parser.parse_args()
    process_audit_pdfs(count=args.count)


if __name__ == "__main__":
    main()
