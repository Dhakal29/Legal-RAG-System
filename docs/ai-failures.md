# "Where the AI Was Wrong" Audit Log

**Project:** Nepal Supreme Court Legal RAG System  
**Submission Requirement:** At least 3 verified entries detailing file/line, what the model produced, detection method, and applied fix.

---

### Entry 1: Deprecated Gemini Embedding Model & 404 Endpoint Failure
- **File & Line:** `rag/vector_store.py` (Line 18, Line 58)
- **What the Model Produced:**
  The AI hardcoded `models/text-embedding-004` as the embedding model for Google Gemini:
  ```python
  result = genai.embed_content(model="models/text-embedding-004", ...)
  ```
- **How It Was Detected:**
  Invoking `POST /api/v1/verdicts/search` resulted in a runtime HTTP 500 / 404 error:
  `Search pipeline error: 404 models/text-embedding-004 is not found for API version v1beta, or is not supported for embedContent.`
- **The Fix Applied (Git Commit `15f1527`):**
  Queried `genai.list_models()` to inspect active embedding methods. Updated the model to `models/gemini-embedding-001` (3072 dimensions) and re-indexed all प्रकरण chunks in `data/vector_store/embeddings.npy`.

---

### Entry 2: Free-Tier Token Burst (429 Resource Exhausted) on Batch Indexing
- **File & Line:** `rag/vector_store.py` (Lines 75–98)
- **What the Model Produced:**
  The AI wrote a tight indexing loop with a fixed 0.5s sleep delay and zero retry/backoff logic:
  ```python
  for chunk in chunks:
      embed = self.get_embedding(chunk.content)
      time.sleep(0.5)
  ```
- **How It Was Detected:**
  During batch indexing of 33 court chunks, the pipeline crashed at chunk 25 with:
  `ResourceExhausted: 429 ... Quota exceeded for metric: generativelanguage.googleapis.com/embed_content_free_tier_tokens, limit: 30000. Please retry in 31.86s.`
- **The Fix Applied (Git Commit `15f1527`):**
  Implemented exponential backoff retry in `get_embedding()` (retrying up to 5 times with `min(wait_seconds * 2.0, 45.0)` delay upon catching 429 / `RESOURCE_EXHAUSTED`) and increased the baseline sleep interval to 1.2s.

---

### Entry 3: Starlette / FastAPI Startup Hook Deprecation Crash
- **File & Line:** `requirements.txt` (Line 9–10) & `api/main.py`
- **What the Model Produced:**
  The AI specified unpinned dependencies `fastapi>=0.115.0` without pinning `starlette`, leading to automatic installation of `starlette==0.49.1`.
- **How It Was Detected:**
  Starting the server with `uvicorn api.main:app` crashed immediately on import with:
  `TypeError: Router.__init__() got an unexpected keyword argument 'on_startup'`
- **The Fix Applied (Git Commit `5090848`):**
  Identified that Starlette 0.40+ removed legacy startup hooks that FastAPI 0.115 relied on. Pinned `starlette==0.38.6` in `requirements.txt`.

---

### Entry 4: Unhandled `NoneType` on Optional Court Case Types
- **File & Line:** `ingest/quality_validator.py` (Line 62)
- **What the Model Produced:**
  The AI performed string membership checks on unvalidated metadata dictionaries:
  ```python
  if "रिट" in meta.get("case_type"):
  ```
- **How It Was Detected:**
  When parsing PDF 104566 where the court header omitted the explicit case type, `meta.get("case_type")` was `None`, crashing with:
  `TypeError: argument of type 'NoneType' is not iterable`
- **The Fix Applied:**
  Added defensive coalescing: `case_type = meta.get("case_type") or ""` before any string membership operations.

---

### Entry 5: Bikram Sambat (B.S.) Calendar Day-Count Hallucination
- **File & Line:** `ingest/validator.py` (Lines 24–48)
- **What the Model Produced:**
  The AI initially suggested parsing court dates using Python's standard `datetime.strptime()` library with Gregorian assumptions.
- **How It Was Detected:**
  Authentic B.S. dates (e.g. `२०८०।०९।१३` or Baishakh dates with 31/32 days) threw `ValueError` or falsely rejected authentic Nepali judgments as invalid Gregorian future dates.
- **The Fix Applied:**
  Replaced all standard datetime libraries with a dedicated Bikram Sambat boundary validator (`validate_bs_date()`):
  $$\text{Year} \in [2010, 2090], \quad \text{Month} \in [1, 12], \quad \text{Day} \in [1, 32]$$

---

### Entry 6: Single-Token Substring Bleed in Query Expander
- **File & Line:** `rag/query_expander.py` (Lines 60–66)
- **What the Model Produced:**
  The AI's token-matching loop used `any(word in clean_q for word in trigger.split())` for multi-word trigger phrases.
- **How It Was Detected:**
  When testing the civil service query `"बढुवा बदर र रिक्त पदपूर्ति सम्बन्धी विवाद"`, the word `"सम्बन्धी"` matched the split token of `"सम्बन्ध विच्छेद"` (divorce). As a result, the query expander erroneously enriched a government promotion dispute with divorce concepts (`लोग्ने स्वास्नीको महल`, `सम्बन्धविच्छेद`).
- **The Fix Applied (Git Commit `f66035d`):**
  - Restricted trigger matching to exact full phrase containment (`if trigger in clean_q`) to prevent single-token false positives.
  - Added dedicated trigger categories for civil service and promotion disputes (`बढुवा_पदपूर्ति`), properly mapping to *निजामती सेवा ऐन, २०४९*, *दफा ७क. पदपूर्ति*, and *लोक सेवा आयोग*.
