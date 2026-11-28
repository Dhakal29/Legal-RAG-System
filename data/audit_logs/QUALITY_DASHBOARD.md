# 🛡️ Legal RAG Ingestion Quality & Observability Dashboard

**Last Updated (UTC):** 2026-11-28 16:07:43  
**Total Ingested Documents:** 3 | **Average Health Score:** 91.3%

## Executive Summary

| Metric | Count | Status |
| :--- | :--- | :--- |
| ✅ Clean Pass | **0** | Ready for Vector DB |
| 🔧 Auto-Remediated | **3** | Repaired & Safe |
| ⛔ Quarantined | **0** | Blocked from Indexing |

## Document Processing Ledger

| Document ID | Status | Health Score | Detected Issues | Auto-Remediation Applied |
| :--- | :--- | :--- | :--- | :--- |
| `NKP-PDF-102994` | 🟡 REMEDIATED | **100.0%** | [INFO] ERR_MISSING_PARAGRAPHS: Source document contains numbered paragraphs (प्रकरण), but none were captured. | None Required |
| `NKP-PDF-102994` | 🟡 REMEDIATED | **97.0%** | [WARNING] ERR_UNRESOLVED_FONT_GLYPHS: Unresolved legacy font glyphs detected: ['µ', 'Æ']<br>[INFO] ERR_MISSING_PARAGRAPHS: Source document contains numbered paragraphs (प्रकरण), but none were captured. | Cleaned legacy font glyph artifacts from summaries. |
| `NKP-PDF-104566` | 🟡 REMEDIATED | **77.0%** | [WARNING] ERR_UNRESOLVED_FONT_GLYPHS: Unresolved legacy font glyphs detected: ['Õ', 'Æ', '±', 'Ö']<br>[INFO] ERR_MISSING_PARAGRAPHS: Source document contains numbered paragraphs (प्रकरण), but none were captured.<br>[WARNING] ERR_BENCH_JUDGE_COUNT_MISMATCH: पूर्ण इजलास (Full Bench) legally requires 3+ judges, but 2 were extracted: ['टेकÿसाद ढुङ्गाना', 'िनÂयानÆद पाण्डेय']<br>[WARNING] ERR_EMPTY_LITIGANTS: Both petitioner and respondent party lists are empty. | Cleaned legacy font glyph artifacts from summaries. |
