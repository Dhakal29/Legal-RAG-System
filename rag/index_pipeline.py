"""
Index Pipeline (Chunks all structured documents and builds vector/BM25 index)
=============================================================================
Reads ingested structured cases from data/structured_cases/ and raw text from data/cases/
or data/raw_pdfs/, chunks them using the प्रकरण strategy, and populates the vector store.

Usage:
    python rag/index_pipeline.py
"""

import os
import sys
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BASE_DIR))

from rag.chunker import LegalParagraphChunker
from rag.vector_store import LegalVectorStore
from ingest.process_audit_pdfs import extract_first_case_from_pdf, RAW_PDFS_DIR

STRUCTURED_DIR = BASE_DIR / "data" / "structured_cases"


def run_indexing():
    print("=" * 75)
    print("  PHASE 3: PARAGRAPH-LEVEL (प्रकरण) CHUNKING & VECTOR EMBEDDING PIPELINE")
    print("=" * 75)

    chunker = LegalParagraphChunker()
    vector_store = LegalVectorStore()

    all_chunks = []

    # 1. Chunk all available PDF volumes
    pdf_files = list(RAW_PDFS_DIR.glob("*.pdf"))
    for pdf in pdf_files:
        file_id = pdf.stem
        doc_id = f"NKP-PDF-{file_id}"
        json_meta_path = STRUCTURED_DIR / f"case_pdf_{file_id}_structured.json"

        meta_dict = {}
        if json_meta_path.exists():
            with open(json_meta_path, "r", encoding="utf-8") as f:
                meta_dict = json.load(f)

        start_p = 14 if file_id == "102994" else 12
        raw_text = extract_first_case_from_pdf(pdf, start_page=start_p, max_pages=15)
        source_url = meta_dict.get("source", {}).get("source_url", f"https://nkp.gov.np//publication/materials/{file_id}.pdf")

        chunks = chunker.chunk_document(raw_text, meta_dict, doc_id, source_url)
        all_chunks.extend(chunks)

    # 2. Chunk case detail text files in data/cases/ if present
    cases_dir = BASE_DIR / "data" / "cases"
    if cases_dir.exists():
        for txt_file in cases_dir.glob("case_*.txt"):
            cid = txt_file.stem.replace("case_", "")
            doc_id = f"NKP-CASE-{cid}"
            meta_json = cases_dir / f"case_{cid}.json"
            meta_dict = {}
            if meta_json.exists():
                with open(meta_json, "r", encoding="utf-8") as f:
                    meta_dict = json.load(f)

            with open(txt_file, "r", encoding="utf-8") as f:
                raw_text = f.read()

            source_url = f"https://nkp.gov.np/full_detail/{cid}"
            chunks = chunker.chunk_document(raw_text, {"metadata": meta_dict}, doc_id, source_url)
            all_chunks.extend(chunks)

    print(f"\n[indexing] Total structural chunks created: {len(all_chunks)}")
    vector_store.embed_and_index_chunks(all_chunks)
    print("\n✅ Indexing complete! Chunks & embeddings ready for hybrid search.")


if __name__ == "__main__":
    run_indexing()
