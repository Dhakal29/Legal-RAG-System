"""
Ingestion Error Log Persistence Manager
========================================
Maintains and appends entries to data/audit_logs/ingestion_error_log.json
adhering strictly to the IngestionErrorLog schema.
"""

import json
import time
from pathlib import Path
from typing import List
from ingest.error_schema import IngestionErrorEntry, IngestionErrorLog

AUDIT_LOG_DIR = Path(__file__).parent.parent / "data" / "audit_logs"


class IngestionErrorLogManager:
    """
    Manages loading, updating, and exporting ingestion_error_log.json.
    """

    def __init__(self, log_path: Path = AUDIT_LOG_DIR / "ingestion_error_log.json"):
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def record_errors(self, new_entries: List[IngestionErrorEntry]) -> IngestionErrorLog:
        """
        Loads existing error log, merges new entries (avoiding duplicate error_ids),
        updates aggregate metrics, and saves to JSON.
        """
        existing_entries: List[IngestionErrorEntry] = []

        if self.log_path.exists():
            try:
                with open(self.log_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for item in data.get("errors", []):
                        existing_entries.append(IngestionErrorEntry(**item))
            except Exception as e:
                print(f"[warning] Error reading existing error log: {e}")

        # Merge entries by error_id
        entry_map = {e.error_id: e for e in existing_entries}
        for e in new_entries:
            entry_map[e.error_id] = e

        all_errors = list(entry_map.values())

        # Compute aggregate metrics
        critical_unresolved = sum(1 for e in all_errors if e.severity.value == "CRITICAL" and e.remediation_status != "RESOLVED")
        warnings = sum(1 for e in all_errors if e.severity.value == "WARNING")
        remediated = sum(1 for e in all_errors if e.remediation_status == "RESOLVED")
        hitl_count = sum(1 for e in all_errors if e.requires_human_review)

        master_log = IngestionErrorLog(
            log_version="2.0.0",
            last_updated_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            total_errors_recorded=len(all_errors),
            critical_unresolved_count=critical_unresolved,
            warning_count=warnings,
            remediated_count=remediated,
            hitl_queue_count=hitl_count,
            errors=all_errors
        )

        with open(self.log_path, "w", encoding="utf-8") as f:
            f.write(master_log.model_dump_json(indent=2))

        print(f"  [error-log] Persisted {len(all_errors)} errors to {self.log_path.name}")
        return master_log
