# AI Usage & Engineering Process Report

**Project:** Nepal Supreme Court Legal RAG System  
**Document Purpose:** Required Submission Deliverable detailing models used, code provenance (handwritten vs AI-generated), token spend, and engineering retrospectives.  
**Length:** 1 Page (Conforming to Submission Guidelines)

---

## 1. Models & Versions Used

| Component / Task | Model Name & Endpoint | Purpose & Justification |
|---|---|---|
| **Text Embedding & Dense Retrieval** | `models/gemini-embedding-001` (3072 dim, v1beta) | High-dimensional dense representation of Nepali Devanagari legal text and statutory concepts. |
| **Case Entity Extraction (Tier 2 Fallback)** | `gemini-1.5-flash` / `gemini-2.0-flash` | Fast JSON extraction of litigants, judges, and case holdings from noisy OCR text. |
| **Code Generation & Architecture Agent** | Google DeepMind Agentic Assistant | Writing modular Python services, deterministic validators, regex parsers, and Docker orchestration. |

---

## 2. Code Provenance: AI-Generated vs. Hand-Written / Deterministic

| Module / File | Origin | Engineering Rationale |
|---|:---:|---|
| `ingest/ocr_cleaner.py` | **Handcrafted & Rule-Engineered** | Preeti legacy font mapping (`सवō¸च` $\to$ `सर्वोच्च`) and Devanagari Unicode conjuncts require exact character code-point translation, not probabilistic generation. |
| `ingest/validator.py` | **Handcrafted & Rule-Engineered** | Bikram Sambat (B.S.) calendar boundaries (Year $2010–2090$, Month $1–12$, Day $1–32$) require deterministic mathematical validation to avoid LLM hallucinations. |
| `rag/chunker.py` | **Handcrafted Domain Logic** | Supreme Court paragraph boundary regex parsing (`(प्रकरण नं. ५)`, `§ ५`) designed specifically to avoid fixed-token fragmentation of legal holdings. |
| `rag/hybrid_search.py` | **Collaborative / AI-Assisted** | Implementation of Reciprocal Rank Fusion (RRF) algorithm combining BM25 keyword matching with dense vector cosine similarity. |
| `rag/vector_store.py` | **Collaborative / Iteratively Refactored** | Vector index persistence, Gemini client configuration, and exponential backoff retry logic. |
| `api/main.py` | **AI-Generated with Strict Schema** | FastAPI endpoint routing, Pydantic search models, CORS, and health check implementation. |
| `Dockerfile` & `docker-compose.yml` | **AI-Generated with User Tuning** | Multi-stage caching, volume persistence, and environment variable wiring. |

---

## 3. Approximate Token & Cost Spend

- **Embedding Generation:** 33 legal chunks vectorized using `models/gemini-embedding-001` at ~350 tokens per chunk $\approx$ **11,550 tokens**.
- **Case Extraction & Validation:** Processing sample volumes using Gemini Flash $\approx$ **38,000 input tokens / 4,200 output tokens**.
- **Total Estimated Financial Cost:** **$0.00** (Strictly optimized within the **Google Gemini Free Tier** by using sliding-window document cropping, text truncation to 1,500 chars, and local disk persistence).

---

## 4. Retrospective: One Thing We Would Do Differently

If re-architecting from scratch, we would **build an offline synthetic test harness for Bikram Sambat court dates and multi-judge signature blocks *before* writing any extraction prompts.** In this project, discovering irregular court date notations (*e.g., `२०८१।०६।३०` with pipe symbols vs. slashes*) during live ingestion required iterative regex patching. An automated synthetic parser suite would have prevented several extraction re-runs and saved API rate limits.
