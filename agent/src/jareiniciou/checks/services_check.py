"""Critical Windows services and top resource consumer process checks."""

from __future__ import annotations

import platform

import psutil

from jareiniciou.checks.base import run_check_safely
from jareiniciou.config import AgentConfig
from jareiniciou.models import CheckResult


def _check_critical_services(config: AgentConfig) -> CheckResult:
    if platform.system() != "Windows":
        return CheckResult(
            category="services",
            name="critical_services",
            status="skip",
            message="Windows service check skipped on non-Windows host",
        )

    if not config.critical_services:
        return CheckResult(
            category="services",
            name="critical_services",
            status="skip",
            message="No critical services configured",
        )

    states: list[dict[str, str]] = []
    stopped_or_missing: list[str] = []

    for svc_name in config.critical_services:
        try:
            svc = psutil.win_service_get(svc_name)
            info = svc.as_dict()
            svc_status = str(info.get("status", "unknown")).lower()
            states.append({"name": svc_name, "status": svc_status})
            if svc_status != "running":
                stopped_or_missing.append(f"{svc_name} ({svc_status})")
        except psutil.NoSuchProcess:
            states.append({"name": svc_name, "status": "not_found"})
            stopped_or_missing.append(f"{svc_name} (not_found)")

    if stopped_or_missing:
        return CheckResult(
            category="services",
            name="critical_services",
            status="fail",
            metric_value=len(states) - len(stopped_or_missing),
            metric_unit="running",
            message=f"Critical service issue(s): {', '.join(stopped_or_missing)}",
            details={"services": states},
        )

    return CheckResult(
        category="services",
        name="critical_services",
        status="pass",
        metric_value=len(states),
        metric_unit="running",
        message=f"All {len(states)} monitored service(s) running",
        details={"services": states},
    )


def _check_top_processes() -> CheckResult:
    """Collect top memory consumers without reading process command-line arguments."""
    procs: list[dict[str, object]] = []
    for proc in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            info = proc.info
            mem_info = info.get("memory_info")
            rss_mb = round((mem_info.rss / (1024 * 1024)), 1) if mem_info else 0.0
            procs.append(
                {
                    "pid": info.get("pid"),
                    "name": info.get("name") or "unknown",
                    "memory_mb": rss_mb,
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    top = sorted(procs, key=lambda p: float(p["memory_mb"]), reverse=True)[:5]
    top_label = ", ".join(f"{p['name']} ({p['memory_mb']} MB)" for p in top[:3])

    return CheckResult(
        category="services",
        name="top_memory_processes",
        status="pass",
        metric_value=len(procs),
        metric_unit="processes",
        message=f"Sampled {len(procs)} processes; top RAM: {top_label or 'n/a'}",
        details={"top_processes": top},
    )


def run_services_checks(config: AgentConfig) -> list[CheckResult]:
    """Run critical service and top process checks."""
    return [
        run_check_safely("services", "critical_services", lambda: _check_critical_services(config)),
        run_check_safely("services", "top_memory_processes", _check_top_processes),
    ]
