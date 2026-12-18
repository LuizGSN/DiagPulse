"""Windows Event Log summary check (System & Application Critical/Error counts)."""

from __future__ import annotations

import json
import platform

from jareiniciou.checks.base import run_check_safely, run_subprocess_safe
from jareiniciou.config import AgentConfig
from jareiniciou.models import CheckResult


def _check_recent_critical_events(hours: int) -> CheckResult:
    if platform.system() != "Windows":
        return CheckResult(
            category="events",
            name="event_log_errors",
            status="skip",
            message="Windows Event Log check skipped on non-Windows host",
        )

    ps_cmd = (
        f"$since = (Get-Date).AddHours(-{int(hours)}); "
        "$events = Get-WinEvent -FilterHashtable @{LogName='System','Application'; Level=1,2; StartTime=$since} "
        "-MaxEvents 100 -ErrorAction SilentlyContinue | "
        "Group-Object ProviderName, Id | Sort-Object Count -Descending | Select-Object -First 8 "
        "@{N='source';E={$_.Name}}, @{N='count';E={$_.Count}}; "
        "if ($null -eq $events) { '[]' } else { $events | ConvertTo-Json -Compress }"
    )
    proc = run_subprocess_safe(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
        timeout_sec=10.0,
    )
    if proc.returncode != 0:
        return CheckResult(
            category="events",
            name="event_log_errors",
            status="warn",
            message="Unable to read Windows Event Log",
            details={"stderr": proc.stderr.strip()[:250]},
        )

    raw = proc.stdout.strip() or "[]"
    try:
        parsed = json.loads(raw)
        groups = parsed if isinstance(parsed, list) else [parsed]
    except json.JSONDecodeError:
        groups = []

    total_events = sum(int(g.get("count", 0)) for g in groups if isinstance(g, dict))

    if total_events >= 25:
        status = "warn"
        msg = f"{total_events} Critical/Error event(s) in last {hours}h (elevated)"
    else:
        status = "pass"
        msg = f"{total_events} Critical/Error event(s) in last {hours}h"

    return CheckResult(
        category="events",
        name="event_log_errors",
        status=status,
        metric_value=total_events,
        metric_unit="events",
        message=msg,
        details={"window_hours": hours, "top_sources": groups[:8]},
    )


def run_event_checks(config: AgentConfig) -> list[CheckResult]:
    """Run Windows Event Log error aggregation check."""
    return [
        run_check_safely(
            "events",
            "event_log_errors",
            lambda: _check_recent_critical_events(config.check_event_log_hours),
        )
    ]
