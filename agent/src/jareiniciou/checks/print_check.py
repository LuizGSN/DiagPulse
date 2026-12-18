"""Windows Print Spooler, installed printers, and queued print jobs checks."""

from __future__ import annotations

import json
import platform

import psutil

from jareiniciou.checks.base import run_check_safely, run_subprocess_safe
from jareiniciou.config import AgentConfig
from jareiniciou.models import CheckResult


def _check_print_spooler() -> CheckResult:
    if platform.system() != "Windows":
        return CheckResult(
            category="print",
            name="print_spooler_service",
            status="skip",
            message="Windows-only check skipped on non-Windows host",
        )

    try:
        spooler = psutil.win_service_get("Spooler")
        info = spooler.as_dict()
        svc_status = str(info.get("status", "unknown")).lower()
        start_type = str(info.get("start_type", "unknown")).lower()
    except psutil.NoSuchProcess:
        return CheckResult(
            category="print",
            name="print_spooler_service",
            status="fail",
            message="Windows Print Spooler service was not found",
            critical=True,
        )

    if svc_status != "running":
        return CheckResult(
            category="print",
            name="print_spooler_service",
            status="fail",
            metric_value=svc_status,
            message=f"Print Spooler is {svc_status} (start_type={start_type})",
            details={"status": svc_status, "start_type": start_type},
            critical=True,
        )

    return CheckResult(
        category="print",
        name="print_spooler_service",
        status="pass",
        metric_value="running",
        message=f"Print Spooler running (start_type={start_type})",
        details={"status": svc_status, "start_type": start_type},
    )


def _check_printers_and_queue() -> CheckResult:
    if platform.system() != "Windows":
        return CheckResult(
            category="print",
            name="printer_queues",
            status="skip",
            message="Windows-only check skipped on non-Windows host",
        )

    ps_cmd = (
        "$printers = Get-Printer -ErrorAction SilentlyContinue | "
        "Select-Object Name, PortName, DriverName, PrinterStatus, JobCount; "
        "$printers | ConvertTo-Json -Compress"
    )
    proc = run_subprocess_safe(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
        timeout_sec=8.0,
    )
    if proc.returncode != 0:
        return CheckResult(
            category="print",
            name="printer_queues",
            status="warn",
            message="Could not query installed printers via Get-Printer",
            details={"stderr": proc.stderr.strip()[:300]},
        )

    raw = proc.stdout.strip()
    if not raw:
        return CheckResult(
            category="print",
            name="printer_queues",
            status="pass",
            metric_value=0,
            metric_unit="printers",
            message="No printers installed on this station",
            details={"printers": []},
        )

    try:
        parsed = json.loads(raw)
        items = parsed if isinstance(parsed, list) else [parsed]
    except json.JSONDecodeError:
        return CheckResult(
            category="print",
            name="printer_queues",
            status="warn",
            message="Unable to parse Get-Printer JSON output",
        )

    PRINTER_STATUS_FLAGS = {
        1: "Paused",
        2: "Error",
        4: "PendingDeletion",
        8: "PaperJam",
        16: "PaperOut",
        64: "PaperProblem",
        128: "Offline",
        1024: "Printing",
        131072: "TonerLow",
        262144: "NoToner",
        67108864: "ServerUnknown",
    }

    def _decode_status(val: object) -> str:
        if isinstance(val, int):
            if val in (0, 3):
                return "Normal"
            labels = [label for bit, label in PRINTER_STATUS_FLAGS.items() if val & bit]
            return ", ".join(labels) if labels else f"Status({val})"
        return str(val or "Unknown")

    printers: list[dict[str, object]] = []
    errored: list[str] = []
    queued_jobs = 0

    for item in items:
        name = str(item.get("Name", "unknown"))
        status_val = item.get("PrinterStatus")
        status_label = _decode_status(status_val)
        job_count = int(item.get("JobCount") or 0)
        queued_jobs += job_count
        printers.append(
            {
                "name": name,
                "port": str(item.get("PortName", "")),
                "driver": str(item.get("DriverName", "")),
                "printer_status": status_label,
                "job_count": job_count,
            }
        )
        # Treat ServerUnknown (67108864) on idle shared network printers as informational unless jobs are stuck
        is_hard_error = (
            isinstance(status_val, int)
            and (status_val & (1 | 2 | 4 | 8 | 16 | 64 | 128 | 262144)) != 0
        ) or (
            isinstance(status_val, str)
            and status_val.lower() not in ("normal", "idle", "printing", "serverunknown")
        )
        if is_hard_error:
            errored.append(f"{name} ({status_label})")

    if errored or queued_jobs > 10:
        return CheckResult(
            category="print",
            name="printer_queues",
            status="warn",
            metric_value=queued_jobs,
            metric_unit="jobs",
            message=f"{len(printers)} printer(s); {queued_jobs} queued job(s); issues on: {', '.join(errored) or 'queue backlog'}",
            details={"printers": printers[:20], "errored_printers": errored},
        )

    return CheckResult(
        category="print",
        name="printer_queues",
        status="pass",
        metric_value=len(printers),
        metric_unit="printers",
        message=f"{len(printers)} printer(s) ready, {queued_jobs} queued job(s)",
        details={"printers": printers[:20]},
    )


def run_print_checks(config: AgentConfig) -> list[CheckResult]:
    """Run print spooler and printer queue checks when enabled."""
    if not config.check_print_spooler:
        return [
            CheckResult(
                category="print",
                name="print_spooler_service",
                status="skip",
                message="Print checks disabled in configuration",
            )
        ]

    return [
        run_check_safely("print", "print_spooler_service", _check_print_spooler),
        run_check_safely("print", "printer_queues", _check_printers_and_queue),
    ]
