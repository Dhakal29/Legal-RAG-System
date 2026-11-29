# System Architecture & Engineering Strategy: Nepal Supreme Court Legal RAG System

**Author:** System Engineering Team  
**Scope:** Production-Grade Legal Ingestion, Validation, Structural Retrieval & Distributed Architecture for Supreme Court of Nepal (NKP) Verdicts  
**Version:** 2.0 (Phases 1–5 Technical Whitepaper)

---

## Executive Summary

The **Nepal Supreme Court Legal RAG System** is an enterprise-scale, domain-specific retrieval-augmented generation engine engineered to process, validate, index, and retrieve hundreds of thousands of judicial decisions published by the Nepal Kanoon Patrika (NKP). 

Unlike generic document RAG systems, judicial retrieval over Nepali legal judgments faces critical domain challenges:
1. **Severe OCR & Legacy Encoding Noise:** Official gazettes from 2010 B.S. to the present day alternate between Preeti legacy typewriter font maps, low-DPI scans, non-standard Devanagari ligatures (halanta, conjunct characters like `सवō¸च`), and modern digital layouts.
2. **Strict Calendar & Numerical Precision:** The Bikram Sambat (B.S.) calendar operates on variable month days (29 to 32 days). A single misread digit in a case number (मुद्दा नं.) or decision date (फैसला मिति) can invalidate legal citation validity.
3. **Paragraph-Level Binding Precedents (`प्रकरण` Strategy):** Legal holding (*ratio decidendi*) is established at specific numbered paragraphs (`प्रकरण नं.`), requiring granular chunking that retains parent case context without fragmenting legal rationale.
4. **Colloquial Layperson to Formal Legal Vocabulary Gap:** Citizens query in informal terms (*"सम्पत्ति भागबण्डा कसरी हुन्छ?"*), which must be expanded to formal statutory articles (*मुलुकी देवानी संहिता, २०७४ को दफा २०५–२१६*).

This document outlines the architectural specifications, reliability mechanisms, and production scaling strategy implemented in this system.

---

```mermaid
flowchart TB
    subgraph S1["1. Distributed Scraping & Ingestion Layer"]
        A1["nkp.gov.np / supremecourt.gov.np"] --> A2["Temporal / Celery Scheduled Crawler"]
        A2 --> A3["PDF Downloader & Idempotency Store\n(SHA-256 Checksum Cache)"]
        A3 --> A4["Raw PDF & HTML Ingestion Lake (S3 / Cloud Storage)"]
    end

    subgraph S2["2. OCR Normalization & Deterministic Cleaning"]
        A4 --> B1["Preeti / Legacy Font Transliteration Engine"]
        B1 --> B2["Devanagari Unicode Normalizer\n(Zero-width joiners, conjuncts, Dev digits)"]
        B2 --> B3["Structural Section Boundary Splitting\n(तथ्य / FACTS vs ठहर / HOLDING)"]
    end

    subgraph S3["3. Automated Error Detection & 3-Tier Remediation"]
        B3 --> C1{"Automated Quality Validator\n(OCR refusal, BS dates, missing fields)"}
        C1 -- "Confidence >= 0.90" --> D1["Validated Case JSON Store"]
        C1 -- "Confidence < 0.90" --> C2["Tiered Remediation Engine"]
        C2 --> C3["Tier 1: Deterministic Heuristic Regex Rescuer"]
        C2 --> C4["Tier 2: Refactored VLM Fallback (Gemini with windowing)"]
        C2 --> C5["Tier 3: Human-in-the-Loop Review Queue\n(ingestion_error_log.json + Diff UI)"]
        C5 -. "Manual Correction" .-> D1
    end

    subgraph S4["4. Structural Paragraph Chunking & Knowledge Graph Linking"]
        D1 --> E1["Paragraph-Level Chunker\n(प्रकरण नं. Regex Boundaries)"]
        E1 --> E2["Statutory Linker & Ontology Mapper\n(Act <-> Rules / ऐन <-> नियमावली)"]
        E2 --> E3["Context-Enriched LegalChunk Records"]
    end

    subgraph S5["5. Hybrid Indexing & Retrieval Engine"]
        E3 --> F1["BM25 Lexical Keyword Index"]
        E3 --> F2["Dense Vector Index (Gemini gemini-embedding-001)"]
        
        G1["User Query (Nepali / English)"] --> G2["Semantic Query Expander\n(Layperson colloquial to statutory concepts)"]
        G2 --> F1
        G2 --> F2
        
        F1 --> H1["BM25 Score (Lexical Rank)"]
        F2 --> H2["Cosine Similarity (Dense Rank)"]
        
        H1 & H2 --> H3["Reciprocal Rank Fusion (RRF)\nRRF(d) = sum(w / (60 + rank))"]
        H3 --> I1["FastAPI Search Endpoint (POST /api/v1/verdicts/search)\nGranular Citations: प्रकरण नं., Facts, Holding, Cited Acts"]
    end
```

---

## 1. Error Detection, Monitoring & Remediation System

### 1.1 Automated Monitoring Pipeline Across 100,000+ Court PDFs

To track extraction quality and identify corrupt documents across large volumes of court judgments, the ingestion pipeline implements an **Automated Extraction Confidence Metric ($S_{\text{conf}}$)**:

$$S_{\text{conf}} = w_1 S_{\text{meta}} + w_2 S_{\text{dates}} + w_3 S_{\text{structure}} + w_4 S_{\text{ocr}}$$

Where weights are empirically distributed based on citation criticality:
- **$S_{\text{meta}}$ (0.30):** Presence and format validity of required metadata: Case Number (`मुद्दा नं.`), Decision Number (`फैसला/निर्णय नं.`), Bench Type (`इजलास`), and Presiding Judges (`न्यायाधीश`).
- **$S_{\text{dates}}$ (0.25):** Deterministic validity of the decision date against Bikram Sambat calendar rules (Year: $2010 \le Y \le 2090$, Month: $01 \le M \le 12$, Day: $01 \le D \le 32$).
- **$S_{\text{structure}}$ (0.25):** Structural completeness: Presence of both facts (`तथ्य`) and legal holding (`ठहर / आधार`), and detection of at least one paragraph boundary (`प्रकरण नं.`).
- **$S_{\text{ocr}}$ (0.20):** Text sanity: Ratio of valid Devanagari Unicode characters against garbled legacy byte sequences, absence of VLM refusal tokens (`"I cannot process this document"`), and absence of truncated sentence fragments.

Each document is tagged with an operational severity:
- `CRITICAL`: Missing decision number or empty holding section (blocks ingestion).
- `HIGH`: Invalid B.S. date or corrupted case number (requires remediation).
- `MEDIUM`: Unresolved judge names or missing cited acts.
- `LOW`: Minor Preeti ligature spelling normalization warnings.

### 1.2 Developer Tooling: Visual Split-Pane Inspection & Diff UI

For engineering and legal curation teams, an internal developer tool (**Legal Inspector & Diff Studio**) is designed with the following interface components:
- **Dual-Pane Synchronized Viewer:**
  - *Left Pane:* The raw scanned PDF page rendered at high DPI (PDF.js / canvas), with bounding boxes highlighting detected metadata fields.
  - *Right Pane:* The extracted JSON schema and normalized Devanagari text. Hovering over an extracted field (*e.g., फैसला मिति २०८२/०१/०४*) immediately pans and highlights the corresponding coordinate bounding box on the original PDF.
- **Red-Flag Ingestion Triage:**
  - An interactive dashboard driven by `data/audit_logs/ingestion_error_log.json` displaying error distributions grouped by publication year, volume number, and failure mode.
  - One-click filter for `OCR_RECITED_REFUSAL`, `BS_DATE_OVERFLOW`, or `EMPTY_HOLDING`.
- **Side-by-Side Unified Diff:**
  - When a document undergoes automated Tier 1/2 remediation, the UI provides a `git-diff`-style side-by-side colorized diff showing exact changes introduced by the normalization pipeline (e.g., `- सवō¸च` $\to$ `+ सर्वोच्च`).

```
+---------------------------------------------------------------------------------------+
|  Legal Inspector & Diff Studio: NKP-PDF-104566                                        |
+--------------------------------------------+------------------------------------------+
|  [RAW SCANNED PDF VIEW (Page 1)]           |  [EXTRACTED & CLEANED JSON]              |
|  +--------------------------------------+  |  {                                       |
|  | नेपाल कानून पत्रिका, २०८२            |  |    "decision_no": "11511",   [CONF: 0.98]|
|  | निर्णय नं. ११५११                     |  |    "case_no": "081-WF-0012", [CONF: 0.95]|
|  | संवत् २०८१ सालको रिट नं. ०८१-WF-००१२ |  |    "decision_date_bs": "2082/01/04",     |
|  | फैसला मिति: २०८२/१/४                 |  |    "bench_type": "पूर्ण इजलास",          |
|  | [HIGHLIGHTED BOUNDING BOX]           |  |    "judges": [                           |
|  +--------------------------------------+  |      "टेकप्रसाद ढुङ्गाना",                |
|                                            |      "नित्यानन्द पाण्डेय"                |
|                                            |    ]                                     |
|                                            |  }                                       |
+--------------------------------------------+------------------------------------------+
|  Actions: [Approve Extraction]  [Edit Field Manually]  [Re-run Tier 2 LLM Fallback]  |
+---------------------------------------------------------------------------------------+
```

### 1.3 Human-in-the-Loop (HITL) Feedback Loop

When a document fails automated Tier 1 (Heuristic) and Tier 2 (Refactored Prompting) remediation, it is placed into a dead-letter review queue. The human correction lifecycle operates as follows:

```mermaid
sequenceDiagram
    participant Queue as Dead-Letter Audit Queue
    participant Reviewer as Legal Domain Expert
    participant HITL_API as Ingestion Invalidation Service
    participant VectorStore as Vector Store (Gemini-001)
    participant PromptRegistry as Few-Shot Prompt Registry

    Queue->>Reviewer: Flagged Case (e.g. Broken Prakaran Parsing)
    Reviewer->>Reviewer: Inspects raw PDF & edits JSON schema
    Reviewer->>HITL_API: Submits Corrected Golden JSON
    
    par Invalidation & Re-indexing
        HITL_API->>VectorStore: Evict stale chunk embeddings for doc_id
        HITL_API->>VectorStore: Re-chunk corrected text via प्रकरण Strategy
        HITL_API->>VectorStore: Ingest newly generated dense embeddings
    and Continuous Learning Feedback
        HITL_API->>PromptRegistry: Save (Raw OCR Snippet -> Corrected JSON) pair
        PromptRegistry->>PromptRegistry: Dynamically update few-shot prompt bank for Tier 2 LLM
    end
    HITL_API->>Queue: Mark Document Status as VERIFIED_RESOLVED
```

1. **Atomic Cache Invalidation:** The `doc_id` is looked up in the vector index. All old vectors matching `doc_id` are removed from `legal_chunks.json` and `embeddings.npy`.
2. **Re-chunking & Re-embedding:** The corrected JSON is passed to `PrakaranChunker`, chunked with proper paragraph boundaries, and vectorized using `gemini-embedding-001`.
3. **Few-Shot Prompt Bank Enrichment:** Corrected OCR fragments are categorized by failure pattern (*e.g., complex multi-bench signatures*) and appended to the golden few-shot catalog. Subsequent Tier 2 extraction prompts dynamically inject these real-world examples to prevent future extraction failures on similar volumes.

---

## 2. Handling OCR Recitation & Numerical Precision

### 2.1 Bypassing VLM/LLM Safety and Recitation Limits

When extracting verbatim text from multi-page scanned court decisions using Vision-Language Models (such as Gemini 1.5/2.0), models frequently trigger internal **recitation checks** or output truncation (`"I cannot recite copyrighted or verbatim text"`), or hit generation token caps.

To eliminate this vulnerability:
1. **Targeted Analytical Prompt Framing:** The system never asks the model to `"transcribe"` or `"repeat"` the page text. Instead, prompts are framed analytically:
   > *"You are an expert legal data extraction parser. Analyze the provided court page image strictly to output structured legal variables (judges, case number, dates, facts summary, and ratio decidendi) conforming to the provided JSON schema."*
2. **Deterministic Pre-OCR Stripping:** Standardized court banners, headers (*"नेपाल कानून पत्रिका..."*), page footers, and decorative emblems are cropped and parsed via deterministic rule-based engines rather than LLM calls.
3. **Sliding Window Chunking with Bounded Context:** Rather than sending an entire 30-page PDF to an LLM at once (which increases recitation false-positives and token drift), extraction operates over localized logical windows:
   - *Window A (Metadata & Parties):* Pages 1–3 only.
   - *Window B (Facts / तथ्य):* Middle pages matching initial paragraph markers.
   - *Window C (Holding / ठहर):* Last 3–5 pages leading up to the signature block.

### 2.2 Deterministic Validation for 100% Numerical Precision

Vector embeddings are approximate; judicial citations require absolute, mathematical precision. All dates and case numbers pass through a multi-stage deterministic gate before reaching the vector store:

```mermaid
flowchart LR
    A["Raw Extracted Text"] --> B["Preeti Ligature Cleaner\n(सवō¸च -> सर्वोच्च)"]
    B --> C["Arabic-to-Devanagari / Unicode Normalizer\n(०-९ and 0-9 unified)"]
    C --> D{"Regex Case Number Anchor\n^([०-९0-9]{3})-([A-Z]{2,4})-([०-९0-9]{4})$"}
    D -- "Invalid" --> E["Flag CORRUPTED_CASE_NO"]
    D -- "Valid" --> F{"B.S. Calendar Range Gate\n2010 <= Y <= 2090\n01 <= M <= 12\n01 <= D <= 32"}
    F -- "Invalid Date" --> G["Flag IMPOSSIBLE_BS_DATE"]
    F -- "Valid Date" --> H["Verified Canonical Metadata"]
```

1. **Character Code Point Normalization:** Maps both Western ASCII digits (`0-9`) and Devanagari numerals (`०-९`) to a uniform numeric representation, eliminating encoding-induced search misses.
2. **Strict Regex Anchors:** Case numbers are validated against official Supreme Court registry templates:
   - Writ Petitions: `^[०-९0-9]{3}-WO-[०-९0-9]{4}$` (e.g., `०८१-WO-०३९०`)
   - Criminal/Civil Appeals: `^[०-९0-9]{3}-[A-Z]{2}-[०-९0-9]{4}$`
3. **Bikram Sambat Calendar Constraints:** Any date claiming months $> 12$ or days $> 32$ is rejected. For ambiguous dates (e.g., where month and day order are inverted), the validator cross-references the filing year in the case number (`०८१ सालको रिट` implies verdict date must be $\ge 2081$ B.S.).

---

## 3. Act-to-Regulation (Act $\leftrightarrow$ Niyamawali) Semantic Linking

### 3.1 Beyond Exact String Matches: Statutory Hierarchy Mapping

In Nepali jurisprudence, an **Act (ऐन)** passed by Parliament creates broad legal mandates, while **Administrative Rules / Regulations (नियमावली)** promulgated by the Executive (via delegated legislation - *प्रत्यायोजित विधायन*) provide procedural and operational rules. 

A verdict citing *"सर्वोच्च अदालत नियमावली, २०४९ को नियम ३"* is fundamentally interpreting the constitutional and statutory mandate of the *न्याय प्रशासन ऐन* and the *नेपालको संविधान*.

Exact string matching fails because:
- Citations vary widely: *"सर्वोच्च अदालत नियमावली"*, *"सर्वोच्च नियमावली"*, *"अदालत नियमावली २०४९"*.
- The parent enabling Act is often not explicitly repeated in the same sentence as the rule citation.

### 3.2 Automated Act $\leftrightarrow$ Regulation Graph Ontology

The system implements a structured **Statutory Knowledge Graph**:

```mermaid
graph TD
    Const["नेपालको संविधान\n(Constitution of Nepal)"]
    JAA["न्याय प्रशासन ऐन, २०७३\n(Administration of Justice Act)"]
    CivilCode["मुलुकी देवानी संहिता, २०७४\n(Civil Code)"]
    CivilProc["मुलुकी देवानी कार्यविधि संहिता, २०७४\n(Civil Procedure Code)"]
    
    SCR["सर्वोच्च अदालत नियमावली, २०७४\n(Supreme Court Rules)"]
    DistRules["जिल्ला अदालत नियमावली, २०७५\n(District Court Rules)"]
    
    Const -->|"Enables / Authorizes"| JAA
    JAA -->|"Delegates Rule-Making Power (दफा ३१)"| SCR
    CivilCode -->|"Procedural Implementation"| CivilProc
    CivilProc -->|"Court Operations"| DistRules
    
    Prakaran["फैसला: प्रकरण नं. ५\n(Interim Order Ruling)"] -.->|"Cites Rule 3(1)"| SCR
    Prakaran -.->|"Inferred Statutory Hierarchy"| JAA
    Prakaran -.->|"Inferred Constitutional Basis (धारा १३३)"| Const
```

#### Graph Construction & Semantic Traversal:
1. **Delegated Authority Discovery:** When an Act is ingested, the pipeline parses standard enabling clauses (typically titled *"नियम बनाउने अधिकार"* - usually Section 30–35 of the Act). It extracts the names of authorized Rules/Niyamawalis and stores a directed edge:
   $$\text{Act} \xrightarrow{\text{DELEGATES\_AUTHORITY}} \text{Regulation}$$
2. **Hierarchical Metadata Ingestion:** When a chunk mentions a Rule (*e.g., सर्वोच्च अदालत नियमावली*), the pipeline traverses the graph upward to automatically append the parent Act (*न्याय प्रशासन ऐन*) and Constitutional Articles (*धारा १३३ / १४४*) into the chunk's `referenced_statutes` metadata array.
3. **Cross-Statutory Expansion at Retrieval Time:** If a user searches for requirements under an Act, the retrieval engine expands the query using graph neighbors to simultaneously score chunks that cite the governing Niyamawali.

---

## 4. Granular Precedent (`प्रकरण`) Indexing & Vague Query Mapping

### 4.1 Hierarchical Context Injection

Splitting court judgments into individual paragraphs (`प्रकरण नं.`) is essential for granular citation. However, an isolated chunk such as:
> *"(प्रकरण नं. ४) यसमा अन्तरिम आदेश जारी हुने कुनै वस्तुगत आधार नदेखिँदा मागबमोजिमको आदेश जारी गर्न मिलेन।"*

lacks the surrounding context: What was the dispute about? Who were the parties? Who was the judge?

To resolve this without increasing chunk token bloat, the system uses **Hierarchical Context Enrichment**:

```
+-----------------------------------------------------------------------------------------+
| LegalChunk Structure (Enriched Ingestion Payload)                                       |
+-----------------------------------------------------------------------------------------+
| [System Context Header - Pre-pended for Embeddings & LLM Prompting]                     |
| मुद्दा: ०८१-WF-००१२ (धनबहादुर वली वि. परराष्ट्र मन्त्रालय)                               |
| इजलास: पूर्ण इजलास | न्यायाधीश: टेकप्रसाद ढुङ्गाना, तिलप्रसाद श्रेष्ठ                     |
| फैसला मिति: २०८२/०१/०४ | खण्ड: HOLDING (ठहरका आधार)                                     |
|                                                                                         |
| [Body Content]                                                                          |
| (प्रकरण नं. ४) अन्तरिम आदेश माग भएको सन्दर्भमा सुविधाको सन्तुलन र अपूरणीय क्षतिको...    |
|                                                                                         |
| [Structured Metadata for Filtering]                                                     |
| { "decision_no": "11511", "year_bs": "2082", "prakaran_no": 4,                          |
|   "cited_acts": ["मुलुकी देवानी कार्यविधि संहिता, २०७४", "नेपालको संविधान"] }           |
+-----------------------------------------------------------------------------------------+
```

During vector search, the embedding captures both the granular legal reasoning and the overarching legal controversy. During generation, the LLM cites the exact paragraph number alongside the official case citation.

### 4.2 Resolving Layperson / Vague Queries

Non-lawyers describe disputes using colloquial Nepali rather than legal terminology:

| Layperson Query | Colloquial Meaning | Mapped Formal Statutory Concepts (Expanded) |
|---|---|---|
| *"सम्पत्ति अंश कसरी पाउने?"* | Property partition among family | *मुलुकी देवानी संहिता २०७४, भाग ३ परिच्छेद १० (अंशबण्डा सम्बन्धी व्यवस्था), मानो छुट्टिएको मिति, तायदाती फाँटवारी* |
| *"कामबाट निकालिदियो के गर्ने?"* | Unlawful employment termination | *श्रम ऐन २०७४ दफा १४५/१६१, प्राकृतिक न्यायको सिद्धान्त (audi alteram partem), गैरकानूनी बर्खास्तगी, पुनर्बहाली* |
| *"जग्गा मिचेर बाटो बनायो"* | Land encroachment without consent | *मुलुकी देवानी कार्यविधि संहिता दफा १५६ (अन्तरिम आदेश), सम्पत्तिको हक (संविधान धारा २५), मुआब्जा/क्षतिपूर्ति* |
| *"अन्तरिम आदेश रोक्ने उपाय"* | Challenging / stopping an interim order | *अन्तरिम आदेश खारेजी, मुलुकी देवानी कार्यविधि संहिता दफा १५८, सुविधाको सन्तुलन, पूर्वावस्था (status quo ante)* |

The `QueryExpander` module implements a hybrid approach:
1. **Deterministic Legal Thesaurus:** Fast dictionary mapping for frequent common legal disputes in Nepal.
2. **Embedding-Space Query Resolution:** Dense embeddings of the raw query are projected into the vector space where legal concepts reside, pulling the most relevant holding chunks even when exact terms differ.

---

## 5. Production Ingestion Scaling

### 5.1 Distributed Ingestion Architecture for `nkp.gov.np`

The official portal (`nkp.gov.np`) experiences intermittent downtime, slow bandwidth, and server-side CodeIgniter routing inconsistencies. A production-grade daily ingestion architecture is designed around asynchronous distributed queues:

```mermaid
flowchart TD
    Cron["Distributed Cron Scheduler\n(Temporal.io / Celery Beat)"] --> Dispatcher["Scrape Task Dispatcher"]
    
    subgraph QueueSystem["Distributed Task Broker (RabbitMQ / Redis)"]
        Q_Discovery["Discovery Queue\n(Catalog & Bulletin Crawling)"]
        Q_Download["Download Queue\n(PDF Fetch with Rate Limiting)"]
        Q_Process["Processing Queue\n(OCR Clean + Chunk + Vectorize)"]
        Q_DLQ["Dead-Letter Queue (DLQ)\n(Failed Extraction Triage)"]
    end

    Dispatcher --> Q_Discovery
    Q_Discovery --> W_Disc["Discovery Workers\n(Detect new gazette entries)"]
    W_Disc -->|New URLs| Q_Download
    
    W_Disc -->|Check Checksum| Cache[("Redis Checksum Store\n(SHA-256 Idempotency)")]
    
    Q_Download --> W_Down["Download Workers\n(Token Bucket Rate Limiter)"]
    W_Down --> S3[("Document Storage Lake\n(Raw PDFs & HTML)")]
    W_Down -->|Ready for Processing| Q_Process
    
    Q_Process --> W_Proc["Extraction & Embedding Workers\n(Batching & Rate-limited Gemini Calls)"]
    W_Proc --> Postgres[("PostgreSQL\n(Metadata & Full-text)")]
    W_Proc --> VectorDB[("Vector DB / Index Store\n(gemini-embedding-001)")]
    
    W_Proc -- "Exhausted Retries" --> Q_DLQ
    Q_DLQ --> Alerting["Alertmanager -> Slack / PagerDuty / Quality Dashboard"]
```

### 5.2 Key Scalability & Reliability Features

1. **Idempotency & Deduplication:**
   Every downloaded PDF is fingerprinted with a SHA-256 hash. If `nkp.gov.np` republishes an existing volume or modifies metadata, the checksum store prevents redundant OCR processing and duplicate vector store insertions.
2. **Adaptive Token-Bucket Rate Limiting:**
   Government servers are protected from denial-of-service through a distributed token-bucket rate limiter (e.g., maximum 2 concurrent requests, 1.5-second inter-request delay per worker node).
3. **Exponential Backoff & Dead-Letter Queue (DLQ):**
   Transient 503 errors and network timeouts trigger exponential retry backoffs ($2^n$ seconds, up to 5 attempts). Jobs failing permanently are moved to the Dead-Letter Queue without blocking the remaining ingestion pipeline.
4. **Health Telemetry & Metrics (Prometheus / Grafana):**
   The pipeline exports real-time metrics:
   - `nkp_crawler_pages_crawled_total`
   - `nkp_ocr_confidence_score_bucket`
   - `gemini_embedding_latency_seconds`
   - `ingestion_dlq_error_count{reason="bs_date_invalid"}`

---

## 6. Summary: Architectural Guarantees

| Requirement | System Solution |
|---|---|
| **Legacy Preeti & OCR Noise** | Deterministic byte and character repair + ligature normalizer before ingestion |
| **Numerical & Calendar Precision** | B.S. calendar mathematical boundary checks + regex case number anchors |
| **Binding Precedent Retrieval** | Paragraph-level `प्रकरण` chunking enriched with parent case context |
| **Layperson Usability** | Bidirectional colloquial-to-statutory query expansion + hybrid BM25/Vector RRF |
| **Production Scalability** | Distributed task queuing (Celery/RabbitMQ), S3 document lake, and DLQ triage |
| **Observability & HITL** | Automated quality validation dashboard, dual-pane diff tooling, and prompt bank few-shot tuning |
