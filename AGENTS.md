# Agent Configuration & Engineering Protocol

**Project:** Nepal Supreme Court Legal RAG System  
**Configuration File:** Committed Agent Instructions (`AGENTS.md`)  
**Scope:** Rules governing AI behavior, deterministic verification, API constraints, and testing protocols.

---

## 1. Core Operating Constraints

1. **Deterministic Priority Over Generative AI:**
   - Case numbers, B.S. dates, and Preeti legacy font normalization MUST remain 100% deterministic code. Never delegate numerical verification to an LLM.
2. **Calendar Boundary Enforcement:**
   - Bikram Sambat months are 01–12; days are 01–32; years range between 2010 and 2090 B.S.
3. **No Unapproved Dependencies:**
   - Avoid bloated machine learning frameworks. Use Google Gemini embeddings (`models/gemini-embedding-001`) with lightweight NumPy matrix math.
4. **Git Safety:**
   - Never commit or push to Git without user consent. Explain changes before writing.

---

## 2. API Test Payloads & Verification Suite

To verify the search and retrieval pipeline against `POST /api/v1/verdicts/search`, the agent and developers use the following standard test payloads:

### Test Case 1: Formal Legal Question (Interim Orders)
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
*Expected Behavior:* High similarity score on holding chunks (`ठहर`) citing *सुविधाको सन्तुलन (Balance of Convenience)* and *अपूरणीय क्षति (Irreparable Harm)*.

---

### Test Case 2: Layperson / Vague Query (Property Partition Dispute)
```json
{
  "query": "सम्पत्ति अंश कसरी पाउने र भागबण्डा कसरी हुन्छ?",
  "top_k": 3,
  "use_hybrid": true
}
```
*Expected Behavior:* Query expander resolves the query into *मुलुकी देवानी संहिता २०७४, भाग ३ परिच्छेद १० (अंशबण्डा)* and returns relevant property division precedents.

---

### Test Case 3: Metadata Filtered Query (Specific Decision Year & Bench)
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
*Expected Behavior:* Hard metadata filters restrict results strictly to cases decided in year 2082 B.S. by a Full Bench (*पूर्ण इजलास*).

---

### Test Case 4: Lexical vs. Semantic Fallback Check (Exact Case Number Match)
```json
{
  "query": "०८१-WF-००१२",
  "top_k": 1,
  "use_hybrid": true
}
```
*Expected Behavior:* BM25 keyword matching scores rank 1 for case `०८१-WF-००१२`, proving RRF fusion prevents pure dense vector drift on alphanumeric strings.

---

### Test Case 5: Negative / Edge-Case Query (Empty / Noise Query Handling)
```json
{
  "query": "   ",
  "top_k": 3
}
```
*Expected Behavior:* Returns HTTP 400 Bad Request with detail: `"Query cannot be empty."`
