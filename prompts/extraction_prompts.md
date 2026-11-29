# Extraction Prompt Templates & Iteration Notes

**Project:** Nepal Supreme Court Legal RAG System  
**Directory:** `prompts/`  
**Purpose:** Actual prompt templates used for case metadata, facts (तथ्य), and holding (ठहर) extraction with notes detailing evolutionary changes between iterations.

---

## Template 1: Production Extraction Prompt (Current Iteration)

Used in `ingest/extractor.py` and `ingest/remediation_engine.py`:

```text
You are a specialized legal document parser for the Supreme Court of Nepal.
Analyze the following judgment text extracted from the Nepal Kanoon Patrika (NKP).
Extract the structured metadata strictly conforming to the JSON schema below.

JSON SCHEMA:
{
  "case_metadata": {
    "case_name": "Full title (e.g. वादी वि. प्रतिवादी)",
    "case_number": "Standard case number (e.g. ०८१-WO-००१२)",
    "decision_number": "निर्णय नं. / फैसला नं. (numeric string)",
    "decision_date_bs": "YYYY/MM/DD in Bikram Sambat",
    "bench_type": "इजलास (e.g. संयुक्त इजलास / पूर्ण इजलास)",
    "judges": ["List of presiding judge names in Devanagari"]
  },
  "litigants": {
    "plaintiffs": ["Names of petitioners / वादी / निवेदक"],
    "defendants": ["Names of respondents / प्रतिवादी / विपक्षी"]
  },
  "facts_summary": "Concise summary of facts (तथ्य)",
  "holding_summary": "Legal rationale, precedent, and final order (ठहरका आधार)",
  "cited_statutes": ["List of Acts / Rules cited (e.g. मुलुकी देवानी संहिता, २०७४)"]
}

STRICT CONSTRAINTS:
1. Output ONLY valid, parsable JSON. No backticks (```json), no introductory text, no conversational filler.
2. If a field cannot be determined with certainty, set it to null.
3. Dates MUST remain in Bikram Sambat (B.S.). Do NOT convert to Gregorian (A.D.).
4. Do NOT hallucinate judges or statutes; extract strictly from the provided text.
```

---

## Evolutionary Notes: What Changed Between Iterations?

### Iteration 1 (Initial Prototype):
- **Prompt Style:** Conversational prompt: *"Please read this court decision and tell me who the judges were, what the case was about, and what the court decided."*
- **Failure Mode:** Output was free-form Markdown text with narrative bullet points. Pydantic parsing failed completely. The LLM repeatedly converted B.S. dates (*२०८०/०९/१३*) into inaccurate Gregorian conversions (*December 28, 2023*).

### Iteration 2 (JSON Schema Introduction):
- **Change:** Introduced the structured JSON schema.
- **Failure Mode:** LLM wrapped the JSON in ````json ... ```` fences with conversational preamble (*"Here is the extracted legal metadata:"*), breaking automated JSON parsers. It also frequently hallucinated missing judge names when reading multi-page decisions.

### Iteration 3 (Production - Current):
- **Changes Applied:**
  1. Added strict output negative constraints (`Output ONLY valid JSON. No backticks. No conversational filler`).
  2. Added explicit instruction: `Dates MUST remain in Bikram Sambat (B.S.). Do NOT convert to Gregorian`.
  3. Paired with deterministic pre-processing: the input text is pre-filtered for pages 1–3 and the final signature pages to eliminate token waste and prevent OCR recitation refusals.
