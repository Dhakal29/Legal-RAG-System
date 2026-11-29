# Legal RAG System (नेपाल कानून पत्रिका - NKP / Supreme Court of Nepal)

An end-to-end, production-grade Retrieval-Augmented Generation (RAG) system specifically designed for processing, indexing, and querying authentic Nepal Supreme Court verdicts from the Nepal Kanun Patrika (NKP).

The system addresses domain-specific challenges such as legacy font encodings (Preeti / Devanagari OCR noise), Bikram Sambat (B.S.) calendar systems, multi-tiered error remediation, structural paragraph-level chunking (`प्रकरण`), and hybrid dense-sparse search with layperson query resolution.

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph Phase1["Phase 1: Ingestion & OCR Cleaning"]
        A["Official NKP PDFs / HTML Cases"] --> B["Legacy Encoding & OCR Normalization\n(Preeti mapping, conjuncts, Dev digits)"]
        B --> C["Hybrid Extraction\n(Regex Metadata + LLM / Heuristic Fallback)"]
        C --> D["Structured Case JSON\n(Case No, Bench, Date B.S., Facts, Holding)"]
    end

    subgraph Phase2["Phase 2: Validation & Error Remediation"]
        D --> E{"Quality Validator\n(OCR refusal, BS dates, missing fields)"}
        E -- "Pass" --> F["Ingestion Ready"]
        E -- "Fail" --> G["Tiered Remediation Pipeline"]
        G --> H["Tier 1: Deterministic Heuristic Fallback"]
        G --> I["Tier 2: Refactored LLM Fallback"]
        G --> J["Tier 3: Human-In-The-Loop Audit Queue\n(ingestion_error_log.json)"]
    end

    subgraph Phase3["Phase 3: Structural Chunking (प्रकरण Strategy)"]
        F --> K["Paragraph-Level Chunker\n(Regex boundaries: प्रकरण नं. / §)"]
        K --> L["Metadata Enrichment\n(Section Type, Acts/Statutes, Year BS, Bench)"]
        L --> M["LegalChunk Store (legal_chunks.json)"]
    end

    subgraph Phase4["Phase 4: Hybrid Indexing & Retrieval API"]
        M --> N["BM25 Keyword Index"]
        M --> O["Dense Vector Embeddings\n(Google Gemini gemini-embedding-001)"]
        
        P["User Query (Layperson / Legal)"] --> Q["Query Expander\n(Implicit concepts to formal statutory terminology)"]
        Q --> N
        Q --> O
        
        N --> R["BM25 Scores"]
        O --> S["Cosine Similarities"]
        
        R & S --> T["Reciprocal Rank Fusion (RRF)\n(w_bm25 / (60 + r_bm25) + w_dense / (60 + r_dense))"]
        T --> U["POST /api/v1/verdicts/search\n(Granular Citations, Prakaran No, Facts & Holding)"]
    end
```

---

## 📁 Work Structure & Repository Layout

```text
LegalRAGsystem/
├── api/
│   └── main.py                     # FastAPI application (Search endpoint, health check, CORS)
├── rag/
│   ├── chunk_models.py             # Pydantic schemas for LegalChunk, search request & response
│   ├── chunker.py                  # Structural paragraph chunking (प्रकरण boundary parsing)
│   ├── query_expander.py           # Layperson query resolver mapping colloquial terms to legal terms
│   ├── vector_store.py             # Vector indexer (Gemini embedding + local multilingual fallback)
│   ├── hybrid_search.py            # Hybrid search engine combining BM25 & dense vectors with RRF
│   └── index_pipeline.py           # Batch indexing pipeline across structured case files
├── ingest/
│   ├── ocr_cleaner.py              # Preeti legacy font repair, Devanagari normalization & Unicode cleanup
│   ├── validator.py                # Nepali date validation (B.S. calendar) & digit conversion
│   ├── extractor.py                # Structural case parser (Metadata, Litigants, Facts, Holding)
│   ├── quality_validator.py        # Automated error detection (OCR refusals, corrupt dates/case numbers)
│   ├── remediation_engine.py       # 3-Tier fallback & human-in-the-loop audit logging
│   └── process_audit_pdfs.py       # End-to-end PDF processing & verification script
├── data/
│   ├── audit_logs/                 # Ingestion error logs (ingestion_error_log.json, QUALITY_DASHBOARD.md)
│   ├── structured_cases/           # Clean extracted JSON representations of Supreme Court cases
│   └── vector_store/               # Persisted embeddings.npy and legal_chunks.json
├── Dockerfile                      # Production Docker container definition
├── docker-compose.yml              # Multi-container / volume-mounted service configuration
├── .dockerignore                   # Docker build context optimizations
├── requirements.txt                # Unified production dependencies
├── ARCHITECTURE.md                 # 2-3 page system design & engineering strategy (Phase 5)
├── AI_COLLABORATION.md             # AI engineering verification & "Where the AI was wrong" log
└── README.md                       # System documentation
```

---

## 🔍 Hybrid Retrieval & Prakaran Strategy

### 1. Structural Chunking (`प्रकरण` Strategy)
Rather than splitting text by arbitrary token counts (which cuts sentences and legal rationales in half), the system detects native Supreme Court paragraph numbering:
- **Regex Boundary:** `(?:\((?:प्रकरण\s*नं\.?|प्रकरण)\s*([०-९0-9]+)\)|§\s*([०-९0-9]+)|(?:^|\n)\s*([०-९0-9]+)\.\s+)`
- **Partitioning:** Separates factual background (`FACTS` / तथ्य) from binding legal precedents (`HOLDING` / ठहरका आधार).
- **Metadata Enrichment:** Automatically associates decision numbers, bench types, decision year B.S., and cited Acts/Statutes (*e.g., मुलुकी देवानी कार्यविधि संहिता, नेपालको संविधान*).

### 2. Reciprocal Rank Fusion (RRF)
Fuses exact keyword matching from BM25 with dense semantic vector cosine similarity:
$$\text{RRF Score}(d) = \frac{w_{\text{BM25}}}{60 + \text{rank}_{\text{BM25}}(d)} + \frac{w_{\text{Dense}}}{60 + \text{rank}_{\text{Dense}}(d)}$$

### 3. Layperson Query Expansion
Colloquial queries lacking technical terminology are expanded into statutory concepts:
- *e.g.* `"अन्तरिम आदेश जारी हुने आधार के हुन्?"` $\to$ maps to *मुलुकी देवानी कार्यविधि संहिता, २०७४ को दफा १५६/१५८*, *सुविधाको सन्तुलन (Balance of Convenience)*, and *अपरिवर्तनीय क्षति (Irreparable Harm)*.

---

## 🚀 API Specification & Payloads

### `POST /api/v1/verdicts/search`

Retrieves ranked legal verdict chunks with granular paragraph citations.

#### Example Request Payload
```json
{
  "query": "अन्तरिम आदेश जारी हुने आधार र शर्तहरू के के हुन्?",
  "top_k": 5,
  "filters": {
    "year_bs": "2080",
    "bench_type": "संयुक्त इजलास"
  },
  "use_hybrid": true
}
```

#### Field Descriptions
| Field | Type | Required | Description |
|---|---|---|---|
| `query` | `string` | **Yes** | The legal or layperson search query in Nepali or English. |
| `top_k` | `integer` | No (default: 5) | Number of top results to return. |
| `filters.year_bs` | `string` | No | Filter by Bikram Sambat decision year (e.g., `"2080"`). |
| `filters.bench_type` | `string` | No | Filter by bench type (e.g., `"संयुक्त इजलास"`, `"पूर्ण इजलास"`). |
| `use_hybrid` | `boolean` | No (default: true) | Whether to fuse BM25 and Dense Vectors using RRF. |

#### Example Response Payload
```json
{
  "query": "अन्तरिम आदेश जारी हुने आधार र शर्तहरू के के हुन्?",
  "mapped_legal_concepts": [
    "मुलुकी देवानी कार्यविधि संहिता, २०७४ दफा १५६",
    "सुविधाको सन्तुलन (balance of convenience)",
    "अपरिवर्तनीय क्षति (irreparable loss)"
  ],
  "total_results": 1,
  "results": [
    {
      "chunk_id": "pdf_102994_prakaran_1",
      "prakaran_no": 1,
      "section_type": "HOLDING",
      "decision_no": "102994",
      "case_name": "विनोद कुमार शर्मा वि. नेपाल सरकार",
      "year_bs": "2080",
      "bench_type": "संयुक्त इजलास",
      "judges": ["हरिप्रसाद फुयाल", "तिलप्रसाद श्रेष्ठ"],
      "similarity_score": 0.0328,
      "source_url": "https://supremecourt.gov.np/publication/materials/102994.pdf",
      "content": "(प्रकरण नं. १) अन्तरिम आदेश माग भएको सन्दर्भमा सुविधाको सन्तुलन र अपूरणीय क्षतिको सम्भावनाको वस्तुगत विश्लेषण गरी आदेश जारी गरिनुपर्ने हुन्छ...",
      "cited_acts": [
        "मुलुकी देवानी कार्यविधि संहिता, २०७४",
        "नेपालको संविधान"
      ]
    }
  ]
}
```

### `GET /health`
Returns system health, total indexed chunks, and active embedding backend.

---

## 🐳 Running with Docker

### Using Docker Compose (Recommended)
```bash
# Set your Gemini API key
export GEMINI_API_KEY="your-gemini-api-key"

# Build and start container
docker-compose up --build
```

### Using Docker CLI
```bash
docker build -t legal-rag-api .
docker run -p 8000:8000 -e GEMINI_API_KEY="your-gemini-api-key" legal-rag-api
```

Once started, access:
- **Interactive OpenAPI Documentation:** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/health`
- **Search Endpoint:** `http://localhost:8000/api/v1/verdicts/search`

---

## 🛠️ Local Development Setup

```bash
# 1. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Index cases into vector store
python rag/index_pipeline.py

# 4. Run FastAPI development server
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```
