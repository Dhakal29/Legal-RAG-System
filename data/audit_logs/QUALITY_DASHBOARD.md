# 🛡️ Legal RAG Ingestion Quality & Observability Dashboard

**Last Updated (UTC):** 2026-11-29 09:23:17  
**Total Ingested Documents:** 7 | **Average Health Score:** 90.3%

## Executive Summary

| Metric | Count | Status |
| :--- | :--- | :--- |
| ✅ Clean Pass | **0** | Ready for Vector DB |
| 🔧 Auto-Remediated | **7** | Repaired & Safe |
| ⛔ Quarantined | **0** | Blocked from Indexing |

## Document Processing Ledger

| Document ID | Status | Health Score | Detected Issues | Auto-Remediation Applied |
| :--- | :--- | :--- | :--- | :--- |
| `NKP-PDF-102994` | 🟡 REMEDIATED | **100.0%** | [INFO] ERR_MISSING_PARAGRAPHS: Source document contains numbered paragraphs (प्रकरण), but none were captured. | None Required |
| `NKP-PDF-102994` | 🟡 REMEDIATED | **97.0%** | [WARNING] ERR_UNRESOLVED_FONT_GLYPHS: Unresolved legacy font glyphs detected: ['µ', 'Æ']<br>[INFO] ERR_MISSING_PARAGRAPHS: Source document contains numbered paragraphs (प्रकरण), but none were captured. | Cleaned legacy font glyph artifacts from summaries. |
| `NKP-PDF-104566` | 🟡 REMEDIATED | **77.0%** | [WARNING] ERR_UNRESOLVED_FONT_GLYPHS: Unresolved legacy font glyphs detected: ['Õ', 'Æ', '±', 'Ö']<br>[INFO] ERR_MISSING_PARAGRAPHS: Source document contains numbered paragraphs (प्रकरण), but none were captured.<br>[WARNING] ERR_BENCH_JUDGE_COUNT_MISMATCH: पूर्ण इजलास (Full Bench) legally requires 3+ judges, but 2 were extracted: ['टेकÿसाद ढुङ्गाना', 'िनÂयानÆद पाण्डेय']<br>[WARNING] ERR_EMPTY_LITIGANTS: Both petitioner and respondent party lists are empty. | Cleaned legacy font glyph artifacts from summaries. |
| `NKP-PDF-102994` | 🟡 REMEDIATED | **100.0%** | [INFO] ERR_MISSING_PARAGRAPHS: Source document contains numbered paragraphs (प्रकरण), but none were captured. | None Required |
| `NKP-PDF-104566` | 🟡 REMEDIATED | **77.0%** | [WARNING] ERR_UNRESOLVED_FONT_GLYPHS: Unresolved legacy font glyphs detected: ['Õ', 'Æ', '±', 'Ö']<br>[INFO] ERR_MISSING_PARAGRAPHS: Source document contains numbered paragraphs (प्रकरण), but none were captured.<br>[WARNING] ERR_BENCH_JUDGE_COUNT_MISMATCH: पूर्ण इजलास (Full Bench) legally requires 3+ judges, but 2 were extracted: ['टेकÿसाद ढुङ्गाना', 'िनÂयानÆद पाण्डेय']<br>[WARNING] ERR_EMPTY_LITIGANTS: Both petitioner and respondent party lists are empty. | Cleaned legacy font glyph artifacts from summaries. |
| `NKP-PDF-102994` | 🟡 REMEDIATED | **97.0%** | [INFO] ERR_MISSING_PARAGRAPHS: Source document contains numbered paragraphs (प्रकरण), but none were captured. | Logged informational discrepancy; non-blocking. |
| `NKP-PDF-104566` | 🟡 REMEDIATED | **84.0%** | [INFO] ERR_MISSING_PARAGRAPHS: Source document contains numbered paragraphs (प्रकरण), but none were captured.<br>[WARNING] ERR_BENCH_JUDGE_COUNT_MISMATCH: पूर्ण इजलास (Full Bench) legally requires 3+ judges, but 2 were extracted: ['टेकÿसाद ढुङ्गाना', 'िनÂयानÆद पाण्डेय']<br>[WARNING] ERR_EMPTY_LITIGANTS: Both petitioner and respondent party lists are empty. | Logged informational discrepancy; non-blocking.<br>Recovered complete judge bench via deep header rescan: ['टेकÿसाद ढुङ्गाना', 'िनÂयानÆद पाण्डेय', 'ितलÿसाद श्रेष्ठ', 'सुिनलकु मार पोखरेल'].<br>Inspected and retained with health penalty. |
