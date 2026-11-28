"""
Phase 2 Quality Gatekeeper Pipeline
====================================
Orchestrates:
1. Ingestion of target PDFs from the audit CSV.
2. OCR & text extraction.
3. Hybrid structure parsing (Regex + LLM).
4. Automated Quality Inspection & Error Detection (Phase 2).
5. Self-Healing Auto-Remediation (Phase 2).
6. Routing:
   - Passing/Remediated cases -> data/structured_cases/
   - Unresolved critical errors -> data/quarantined_cases/
7. Observability Logging & Dashboard generation (data/audit_logs/).

Usage:
    python ingest/gatekeeper.py --count 2
"""

import os
import sys
import argparse
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BASE_DIR))

from ingest.process_audit_pdfs import load_audit_csv_records, download_pdf, extract_first_case_from_pdf, CSV_PATH, RAW_PDFS_DIR
from ingest.extractor import ResilientLegalExtractor
from ingest.quality_validator import QualityValidator
from ingest.remediation_engine import AutoRemediationEngine
from ingest.observability import ObservabilityLogger
from ingest.schema import CaseDocument, CaseMetadata, Litigants, LegalContent, SourceTracking

STRUCTURED_CASES_DIR = BASE_DIR / "data" / "structured_cases"
QUARANTINE_DIR = BASE_DIR / "data" / "quarantined_cases"


def run_quality_gatekeeper(count: int = 2):
    load_dotenv(BASE_DIR / ".env")
    api_key = os.environ.get("GEMINI_API_KEY")

    RAW_PDFS_DIR.mkdir(parents=True, exist_ok=True)
    STRUCTURED_CASES_DIR.mkdir(parents=True, exist_ok=True)
    QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("  PHASE 2: LEGAL INGESTION QUALITY GATEKEEPER & OBSERVABILITY FRAMEWORK")
    print(f"  Target: Process {count} official NKP documents with full automated audit")
    print("=" * 80)

    records = load_audit_csv_records(CSV_PATH)
    if not records:
        print("[error] No audit CSV records found.")
        return

    selected = records[:count]

    extractor = ResilientLegalExtractor(api_key=api_key)
    validator = QualityValidator()
    remediator = AutoRemediationEngine()
    logger = ObservabilityLogger()

    summary_results = []

    for idx, rec in enumerate(selected, 1):
        file_id = rec["file_id"]
        working_url = rec["working_url"]
        broken_url = rec.get("broken_url_on_page", "")
        doc_id = f"NKP-PDF-{file_id}"

        print(f"\n[{idx}/{count}] Processing Document `{doc_id}` (File: {file_id}.pdf)...")

        # Step 1: Download authentic PDF
        pdf_path = RAW_PDFS_DIR / f"{file_id}.pdf"
        download_pdf(working_url, pdf_path)

        # Step 2: Extract text from PDF
        start_p = 14 if file_id == "102994" else 12
        raw_case_text = extract_first_case_from_pdf(pdf_path, start_page=start_p, max_pages=12)

        # Step 3: Run Hybrid Extraction
        extracted_dict = extractor.parse_document(
            raw_text=raw_case_text,
            source_url=broken_url or working_url,
            doc_id=doc_id
        )
        extracted_dict["source"]["raw_pdf_path"] = str(pdf_path)

        # Step 4: Automated Quality Validation & Error Detection
        print("  -> Running Automated Quality Inspection...")
        violations = validator.inspect(extracted_dict, raw_text=raw_case_text)
        print(f"     Found {len(violations)} issue(s).")
        for v in violations:
            print(f"     • [{v.severity.value}] {v.error_code.value}: {v.message}")

        # Step 5: Self-Healing Auto-Remediation
        remediation_notes = []
        if violations:
            print("  -> Executing Self-Healing Auto-Remediation Engine...")
            extracted_dict, remediation_notes = remediator.remediate(
                extracted_dict, raw_text=raw_case_text, violations=violations
            )
            for note in remediation_notes:
                print(f"     ✓ {note}")

        # Step 6: Observability Evaluation & Logging
        report = logger.evaluate_and_record(
            doc_id=doc_id,
            source_url=working_url,
            violations=violations,
            remediation_notes=remediation_notes
        )
        extracted_dict["source"]["validation_status"] = report.status

        # Step 7: Construct Pydantic CaseDocument
        case_doc = CaseDocument(
            metadata=CaseMetadata(**extracted_dict["metadata"]),
            litigants=Litigants(**extracted_dict["litigants"]),
            legal_content=LegalContent(**extracted_dict["legal_content"]),
            source=SourceTracking(**extracted_dict["source"]),
            raw_text_char_count=extracted_dict["raw_text_char_count"],
            extraction_notes=remediation_notes
        )

        # Step 8: Gatekeeper Routing
        if report.status == "QUARANTINED":
            dest_file = QUARANTINE_DIR / f"case_pdf_{file_id}_quarantined.json"
            print(f"  ⛔ QUARANTINED: Health Score {report.health_score}%. Saved to {dest_file.name}")
        else:
            dest_file = STRUCTURED_CASES_DIR / f"case_pdf_{file_id}_structured.json"
            print(f"  ✅ {report.status}: Health Score {report.health_score}%. Saved to {dest_file.name}")

        with open(dest_file, "w", encoding="utf-8") as f:
            f.write(case_doc.model_dump_json(indent=2))

        summary_results.append(report)

    print("\n" + "=" * 80)
    print("🏁 Phase 2 Quality Gatekeeper Execution Complete!")
    print(f"   Observability Dashboard: data/audit_logs/QUALITY_DASHBOARD.md")
    print(f"   Audit Reports Ledger:   data/audit_logs/ingestion_quality_reports.jsonl")
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(description="Phase 2 Quality Gatekeeper & Observability Pipeline")
    parser.add_argument("--count", type=int, default=2, help="Number of documents to audit (default: 2)")
    args = parser.parse_args()
    run_quality_gatekeeper(count=args.count)


if __name__ == "__main__":
    main()
