"""JSON report serializer."""

from __future__ import annotations

import json
from pathlib import Path

from jareiniciou.models import DiagnosticReport


def write_json_report(report: DiagnosticReport, output_path: Path) -> Path:
    """Write formatted UTF-8 JSON report to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return output_path
