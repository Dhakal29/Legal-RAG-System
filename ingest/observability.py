"""
Observability Dashboard & Ingestion Audit Logger
=================================================
Maintains persistent ingestion audit logs, computes document health scores,
and exports human/machine-readable observability summaries in JSON & Markdown.
"""

import os
import json
import time
from pathlib import Path
from typing import List, Dict, Any
from ingest.quality_models import QualityReport, QualityViolation, ErrorSeverity

AUDIT_LOG_DIR = Path(__file__).parent.parent / "data" / "audit_logs"


class ObservabilityLogger:
    """
    Manages error reporting, score tracking, and log persistence.
    """

    def __init__(self, log_dir: Path = AUDIT_LOG_DIR):
        self.log_dir = log_dir
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.reports_file = self.log_dir / "ingestion_quality_reports.jsonl"
        self.dashboard_md = self.log_dir / "QUALITY_DASHBOARD.md"

    def evaluate_and_record(
        self,
        doc_id: str,
        source_url: str,
        violations: List[QualityViolation],
        remediation_notes: List[str]
    ) -> QualityReport:
        """
        Calculates health score, determines PASS / REMEDIATED / QUARANTINED, and appends to log.
        """
        total_checks = 12
        unresolved_critical = sum(1 for v in violations if v.severity == ErrorSeverity.CRITICAL and not v.is_resolved)
        unresolved_warnings = sum(1 for v in violations if v.severity == ErrorSeverity.WARNING and not v.is_resolved)
        resolved_count = sum(1 for v in violations if v.is_resolved)

        # Health score deduction: Critical = -25%, Warning = -10%, Remediated = -3%
        penalty = (unresolved_critical * 25.0) + (unresolved_warnings * 10.0) + (resolved_count * 3.0)
        health_score = max(0.0, min(100.0, 100.0 - penalty))

        if unresolved_critical > 0 or health_score < 60.0:
            status = "QUARANTINED"
        elif resolved_count > 0 or len(violations) > 0:
            status = "REMEDIATED"
        else:
            status = "PASSED"

        report = QualityReport(
            document_id=doc_id,
            source_url=source_url,
            total_checks=total_checks,
            passed_checks=total_checks - (unresolved_critical + unresolved_warnings),
            health_score=round(health_score, 1),
            status=status,
            violations=violations,
            remediation_summary=remediation_notes,
            evaluated_at_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        )

        # Persist as JSON line
        with open(self.reports_file, "a", encoding="utf-8") as f:
            f.write(report.model_dump_json() + "\n")

        self._update_markdown_dashboard()
        return report

    def _update_markdown_dashboard(self):
        """Generates an executive Markdown dashboard for human auditors."""
        if not self.reports_file.exists():
            return

        reports: List[Dict[str, Any]] = []
        with open(self.reports_file, "r", encoding="utf-8") as f:
            for line in f:
                line_s = line.strip()
                if line_s:
                    reports.append(json.loads(line_s))

        total_docs = len(reports)
        passed_count = sum(1 for r in reports if r["status"] == "PASSED")
        remediated_count = sum(1 for r in reports if r["status"] == "REMEDIATED")
        quarantined_count = sum(1 for r in reports if r["status"] == "QUARANTINED")
        avg_score = sum(r["health_score"] for r in reports) / total_docs if total_docs else 0.0

        md_lines = [
            "# 🛡️ Legal RAG Ingestion Quality & Observability Dashboard",
            "",
            f"**Last Updated (UTC):** {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())}  ",
            f"**Total Ingested Documents:** {total_docs} | **Average Health Score:** {avg_score:.1f}%",
            "",
            "## Executive Summary",
            "",
            "| Metric | Count | Status |",
            "| :--- | :--- | :--- |",
            f"| ✅ Clean Pass | **{passed_count}** | Ready for Vector DB |",
            f"| 🔧 Auto-Remediated | **{remediated_count}** | Repaired & Safe |",
            f"| ⛔ Quarantined | **{quarantined_count}** | Blocked from Indexing |",
            "",
            "## Document Processing Ledger",
            "",
            "| Document ID | Status | Health Score | Detected Issues | Auto-Remediation Applied |",
            "| :--- | :--- | :--- | :--- | :--- |"
        ]

        for r in reports:
            v_msgs = [f"[{v['severity']}] {v['error_code']}: {v['message']}" for v in r.get("violations", [])]
            v_str = "<br>".join(v_msgs) if v_msgs else "None (Clean)"
            rem_str = "<br>".join(r.get("remediation_summary", [])) or "None Required"

            status_badge = "🟢 PASSED" if r["status"] == "PASSED" else ("🟡 REMEDIATED" if r["status"] == "REMEDIATED" else "🔴 QUARANTINED")
            md_lines.append(f"| `{r['document_id']}` | {status_badge} | **{r['health_score']}%** | {v_str} | {rem_str} |")

        with open(self.dashboard_md, "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines) + "\n")
