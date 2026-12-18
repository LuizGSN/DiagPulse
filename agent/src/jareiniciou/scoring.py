"""Deterministic health score and overall status calculation."""

from __future__ import annotations

from jareiniciou.models import CheckResult, OverallStatus, SummaryInfo

WARN_PENALTY = 8
FAIL_PENALTY = 20
CRITICAL_FAIL_PENALTY = 25


def compute_summary(checks: list[CheckResult]) -> SummaryInfo:
    """Compute bounded 0-100 health score and overall status from check results."""
    passed = sum(1 for c in checks if c.status == "pass")
    warnings = sum(1 for c in checks if c.status == "warn")
    failed = sum(1 for c in checks if c.status == "fail")
    skipped = sum(1 for c in checks if c.status == "skip")

    penalty = 0
    has_critical_failure = False

    for check in checks:
        if check.status == "warn":
            penalty += WARN_PENALTY
        elif check.status == "fail":
            if check.critical:
                has_critical_failure = True
                penalty += CRITICAL_FAIL_PENALTY
            else:
                penalty += FAIL_PENALTY

    score = max(0, min(100, 100 - penalty))

    overall_status: OverallStatus
    if score < 60 or has_critical_failure:
        overall_status = "critical"
    elif score < 85 or warnings > 0 or failed > 0:
        overall_status = "warning"
    else:
        overall_status = "healthy"

    return SummaryInfo(
        health_score=score,
        overall_status=overall_status,
        total_checks=len(checks),
        passed=passed,
        warnings=warnings,
        failed=failed,
        skipped=skipped,
    )
