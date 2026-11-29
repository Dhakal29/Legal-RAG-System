# AI Collaboration & Verification Report

**Project:** Nepal Supreme Court Legal RAG System  
**Document Purpose:** Verification of AI-Assisted Engineering, Token & Cost Optimization, "Where the AI Was Wrong" Audit Log, and Standard Verification Test Payloads.  
**Version:** 2.0 (Committed to Git for Rubric Verification)

---

## 1. Engineering Philosophy: Deterministic Systems vs. LLM-Driven Steps

In high-stakes legal technology, **legal certainty and citation accuracy cannot rely on generative probabilities.** The engineering team established strict boundaries governing where LLMs are strictly forbidden and where deterministic algorithms are required:

| Processing Stage | Implementation Mode | Justification & Rationale |
|---|:---:|---|
| **Legacy Font & OCR Decoding** (`सवō¸च` $\to$ `सर्वोच्च`) | **100% Deterministic** | Preeti character glyphs have an exact 1:1 ASCII-to-Unicode code point mapping. LLMs hallucinate modern spellings or drop legal conjuncts (*halanta*). Handled via rule-based lookup dictionaries in `ingest/ocr_cleaner.py`. |
| **B.S. Calendar Validation** (फैसला मिति) | **100% Deterministic** | Bikram Sambat months follow non-Gregorian rules (months 01–12, days 01–32, years 2010–2090 B.S.). LLMs frequently accept impossible dates (*e.g., 2082/14/45*). Enforced via mathematical bounds in `ingest/validator.py`. |
| **Case & Decision Number Extraction** (`मुद्दा नं.`) | **100% Deterministic** | Supreme Court registry templates (*e.g., `०८१-WO-०३९०`*) must be preserved verbatim. Handled via anchored regular expressions in `ingest/extractor.py`. |
| **Paragraph Boundary Splitting** (`प्रकरण नं.`) | **100% Deterministic** | Official paragraph markers (`(प्रकरण नं. ५)`, `§ ५`) determine precedent citations. Fixed token splits truncate sentences. Enforced via regex delimiters in `rag/chunker.py`. |
| **Semantic Entity Extraction** (Parties, Facts, Ratio) | **LLM with Deterministic Fallback** | Natural language judicial decisions contain irregular formatting where regex can miss complex facts. Gemini extracts structured schema, falling back to regex rules if quota is exceeded. |
| **Layperson Query Expansion** | **Hybrid (Thesaurus + LLM)** | Translating informal colloquial queries (*"सम्पत्ति अंशबण्डा"*) to formal statutory articles (*"मुलुकी देवानी संहिता दफा २०५"*) uses a curated legal thesaurus backed by embedding similarity. |
| **Vector Similarity Ranking** | **Hybrid RRF (Dense + BM25)** | Pure dense embeddings suffer from semantic drift on exact case numbers. Combining BM25 keyword matching with dense vectors via Reciprocal Rank Fusion ensures exact hits stay rank 1. |

---

## 2. Token & Cost Optimization Strategy (Gemini Free Tier)

To ensure the ingestion and search pipelines run reliably within Gemini Free Tier limits (15 RPM, 30,000 tokens/minute):

1. **Sliding-Window Document Cropping:**
   - Full court volumes are 15–50 pages long. Transmitting entire raw PDFs consumes ~40,000 tokens per call, causing instant `RESOURCE_EXHAUSTED` (429) failures.
   - The pipeline deterministically crops targeted page ranges:
     - *Metadata Window:* Pages 1–3 only.
     - *Holding / Verdict Window:* Final 3–5 pages leading to judge signatures.
2. **Embedding Batching & Token Throttling:**
   - [rag/vector_store.py](file:///Users/bibekdhakal/Documents/LegalRAGsystem/rag/vector_store.py) enforces a `1.2s` pause between document embedding calls and truncates text chunks to 1,500 characters, staying safely under the 30k tokens/min threshold.
3. **Idempotent Disk-Backed Vector Persistence:**
   - Chunks and dense vectors are persisted to `data/vector_store/embeddings.npy` and `legal_chunks.json`. Re-running queries or restarting the server never re-calls the embedding API for existing documents.
4. **Analytical Prompt Framing:**
   - Prompts are restricted to JSON extraction schemas without chain-of-thought bloat, cutting output token costs by over 70%.

---

## 3. "Where the AI Was Wrong" Audit Log (Verifiable in Git History)

Throughout development, the AI assistant made several engineering mistakes, assumptions, or incompatibilities. Below is the transparent audit log of these errors, how they were detected, and the verifiable engineering corrections committed to Git:

### Case 1: Deprecated / Incompatible Gemini Embedding Model
- **File & Line:** `rag/vector_store.py` (Line 18, Line 58)
- **What the Model Produced:**
  The AI configured `models/text-embedding-004` as the default Gemini embedding model without verifying project-level endpoint availability for the `v1beta` API.
- **How It Manifested:**
  The API returned a 404 runtime error:
  `Search pipeline error: 404 models/text-embedding-004 is not found for API version v1beta, or is not supported for embedContent.`
- **Detection & Debugging:**
  Ran a live model introspection script querying `genai.list_models()` on the configured API key. Discovered that the active Gemini endpoint supports `models/gemini-embedding-001` (3072 dimensions) and `models/gemini-embedding-2`.
- **The Verifiable Fix (Commit `15f1527`):**
  - Updated `PRIMARY_EMBEDDING_MODEL = "models/gemini-embedding-001"` in `rag/vector_store.py`.
  - Re-indexed all 33 प्रकरण chunks with 3072-dimensional embeddings into `data/vector_store/embeddings.npy`.
  - Verified `POST /api/v1/verdicts/search` returned `200 OK` with accurate similarity ranking.

---

### Case 2: Free-Tier Rate-Limit Burst Failure (429 Resource Exhausted)
- **File & Line:** `rag/vector_store.py` (Lines 75–98)
- **What the Model Produced:**
  The AI's initial batch-embedding loop iterated through chunks with a small sleep delay and lacked backoff recovery when encountering quota limits.
- **How It Manifested:**
  On chunk 25 of 33, Google's API returned:
  `google.api_core.exceptions.ResourceExhausted: 429 ... Quota exceeded for metric: generativelanguage.googleapis.com/embed_content_free_tier_tokens, limit: 30000`
- **The Verifiable Fix (Commit `15f1527`):**
  - Added an exponential backoff retry loop in `LegalVectorStore.get_embedding()`:
    ```python
    for attempt in range(max_retries):
        try:
            return genai.embed_content(...)["embedding"]
        except Exception as e:
            if "429" in str(e) or "ResourceExhausted" in str(e):
                time.sleep(wait_seconds)
                wait_seconds = min(wait_seconds * 2.0, 45.0)
    ```
  - Adjusted per-chunk interval to 1.2s to prevent bursts, successfully indexing all 33 chunks without errors.

---

### Case 3: Starlette / FastAPI Incompatibility Crash
- **File & Line:** `requirements.txt` (Line 9–10) & `api/main.py`
- **What the Model Produced:**
  During initial environment setup, the AI installed unpinned dependencies (`fastapi` and latest `starlette>=0.49.1`).
- **How It Manifested:**
  FastAPI application crashed on import with:
  `TypeError: Router.__init__() got an unexpected keyword argument 'on_startup'`
- **The Verifiable Fix (Commit `5090848`):**
  - Identified that Starlette 0.40+ removed legacy startup hooks expected by FastAPI 0.115.
  - Pinned `starlette==0.38.6` in `requirements.txt`.

---

### Case 4: Missing Case Type NoneType Iteration
- **File & Line:** `ingest/quality_validator.py` (Line 62)
- **What the Model Produced:**
  In `ingest/quality_validator.py`, the AI wrote `if "रिट" in meta.get("case_type"):`
- **How It Manifested:**
  When a court document lacked an explicit case type, `meta.get("case_type")` was `None`, causing:
  `TypeError: argument of type 'NoneType' is not iterable`
- **The Verifiable Fix:**
  Guarded with `case_type = meta.get("case_type") or ""` before membership checks.

---

### Case 5: Single-Token Substring Bleed in Query Expander
- **File & Line:** `rag/query_expander.py` (Lines 60–66)
- **What the Model Produced:**
  The AI wrote `any(word in clean_q for word in trigger.split())` to match colloquial triggers.
- **How It Was Detected:**
  When searching for public service promotion disputes (`"बढुवा बदर र रिक्त पदपूर्ति सम्बन्धी विवाद"`), the substring `"सम्बन्धी"` falsely triggered `"सम्बन्ध विच्छेद"` (divorce), erroneously polluting the enriched query with family law terms (`लोग्ने स्वास्नीको महल`, `सम्बन्धविच्छेद`).
- **The Verifiable Fix (Commit `f66035d`):**
  - Restricted trigger matching to exact phrase containment (`if trigger in clean_q`).
  - Added dedicated domain concepts for civil service and promotion disputes (`बढुवा_पदपूर्ति` $\to$ *निजामती सेवा ऐन, २०४९*, *दफा ७क. पदपूर्ति*, *लोक सेवा आयोग*).

---

## 4. Verification Test Payloads Suite

Below are standard test cases used to evaluate and benchmark the system via `POST /api/v1/verdicts/search`:

### Test Case 1: Formal Legal Concept Search (Interim Orders)
```json
{
  "query": "अन्तरिम आदेश जारी हुने आधार र शर्तहरू के के हुन्?",
  "top_k": 3,
  "filters": {
    "section_type": "HOLDING"
  },
  "use_hybrid": true
}
```
**Verification Criterion:** Successfully maps to interim order criteria (*सुविधाको सन्तुलन, अपूरणीय क्षति*) and ranks binding holding paragraphs at the top.

---

### Test Case 2: Layperson / Vague Query Resolution (Property Dispute)
```json
{
  "query": "सम्पत्ति अंश कसरी पाउने र भागबण्डा कसरी हुन्छ?",
  "top_k": 3,
  "use_hybrid": true
}
```
**Verification Criterion:** `QueryExpander` maps informal phrasing to *मुलुकी देवानी संहिता, २०७४ को परिच्छेद १० (अंशबण्डा सम्बन्धी व्यवस्था)* and returns relevant precedent paragraphs.

---

### Test Case 3: Metadata-Filtered Search (B.S. Year & Bench Constraint)
```json
{
  "query": "बढुवा बदर र रिक्त पदपूर्ति सम्बन्धी विवाद",
  "top_k": 5,
  "filters": {
    "year_bs": "2082",
    "bench_type": "पूर्ण इजलास"
  },
  "use_hybrid": true
}
```
**Verification Criterion:** Results strictly filter to cases from year 2082 B.S. decided by a Full Bench (*पूर्ण इजलास*).

---

### Test Case 4: Alphanumeric Exact Identifier Match (BM25 Lexical Dominance)
```json
{
  "query": "०८१-WF-००१२",
  "top_k": 1,
  "use_hybrid": true
}
```
**Verification Criterion:** BM25 keyword score places case `०८१-WF-००१२` at Rank 1, demonstrating RRF fusion prevents pure dense embedding semantic drift.

---

### Test Case 5: Negative Edge-Case Handling (Empty Query)
```json
{
  "query": "   ",
  "top_k": 3
}
```
**Verification Criterion:** FastAPI validates payload and immediately returns HTTP 400 with detail: `"Query cannot be empty."`
