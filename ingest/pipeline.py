"""
Legal Document End-to-End Ingestion Pipeline
==============================================
Orchestrates:
1. Ingestion: Reads the audit CSV (data/nkp_pdf_audit_2026-11-27.csv) to identify
   working Supreme Court mirror URLs for official NKP PDF volumes.
2. Ingests and downloads authentic PDF documents (e.g. 102994.pdf, 104566.pdf)
   directly into data/raw_pdfs/.
3. OCR & Glyph Normalization:
   - Cleans legacy font artifacts and broken ligatures using ingest/ocr_cleaner.py.
4. Resilient Chunked Extraction:
   - Defends against VLM/LLM recitation blocks using semantic chunking & fallback logic.
   - Extracts structured CaseMetadata, Litigants, and LegalContent (Facts vs Holding).
5. Numerical & Citation Validation:
   - Retains high fidelity for Bikram Sambat (B.S.) dates, registry codes, and statutory citations.
6. Schema Export:
   - Serializes extracted cases into clean, validated JSON according to CaseDocument schema.

Usage:
    python ingest/pipeline.py --count 2
"""

import argparse
from pathlib import Path
import sys

BASE_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BASE_DIR))

from ingest.process_audit_pdfs import process_audit_pdfs


def main():
    parser = argparse.ArgumentParser(description="Legal Document Ingestion and Extraction Pipeline")
    parser.add_argument("--count", "--limit", dest="count", type=int, default=2,
                        help="Number of official NKP PDF documents to process (default: 2)")
    args = parser.parse_args()
    process_audit_pdfs(count=args.count)


if __name__ == "__main__":
    main()
