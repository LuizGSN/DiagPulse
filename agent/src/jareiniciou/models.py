"""Typed models for JaReiniciou diagnostic reports (schema v1.0.0)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

CheckStatus = Literal["pass", "warn", "fail", "skip"]
OverallStatus = Literal["healthy", "warning", "critical"]


@dataclass(slots=True)
class CheckResult:
    """Represents the result of a single diagnostic check."""

    category: str
    name: str
    status: CheckStatus
    message: str
    metric_value: float | int | str | None = None
    metric_unit: str | None = None
    details: dict[str, Any] = field(default_factory=dict)
    duration_ms: int = 0
    critical: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Serialize check without internal flags."""
        return {
            "category": self.category,
            "name": self.name,
            "status": self.status,
            "metric_value": self.metric_value,
            "metric_unit": self.metric_unit,
            "message": self.message,
            "details": self.details,
            "duration_ms": self.duration_ms,
        }


@dataclass(slots=True)
class HostInfo:
    """Basic metadata about the diagnosed station."""

    hostname: str
    os_name: str
    os_version: str
    architecture: str
    uptime_seconds: int
    machine_id: str = "MID-UNKNOWN"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SummaryInfo:
    """Aggregated health score and check counts."""

    health_score: int
    overall_status: OverallStatus
    total_checks: int
    passed: int
    warnings: int
    failed: int
    skipped: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class DiagnosticReport:
    """Full versioned report payload matching backend schema v1.0.0."""

    schema_version: str
    report_id: str
    collected_at: str
    unit_code: str | None
    sanitized: bool
    host: HostInfo
    summary: SummaryInfo
    checks: list[CheckResult]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "report_id": self.report_id,
            "collected_at": self.collected_at,
            "unit_code": self.unit_code,
            "sanitized": self.sanitized,
            "host": self.host.to_dict(),
            "summary": self.summary.to_dict(),
            "checks": [check.to_dict() for check in self.checks],
        }
