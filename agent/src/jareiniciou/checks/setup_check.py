"""Setup/post-imaging validation checks for newly provisioned Windows stations."""

from __future__ import annotations

import json
import platform

from jareiniciou.checks.base import run_check_safely, run_subprocess_safe
from jareiniciou.models import CheckResult


def _check_domain_membership() -> CheckResult:
    if platform.system() != "Windows":
        return CheckResult(
            category="setup",
            name="domain_membership",
            status="skip",
            message="Windows-only check skipped on non-Windows host",
        )

    ps_cmd = (
        "$cs = Get-CimInstance Win32_ComputerSystem -ErrorAction SilentlyContinue; "
        "@{ part_of_domain = [bool]$cs.PartOfDomain; domain = [string]$cs.Domain } | ConvertTo-Json -Compress"
    )
    proc = run_subprocess_safe(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
        timeout_sec=8.0,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return CheckResult(
            category="setup",
            name="domain_membership",
            status="warn",
            message="Could not verify domain membership",
        )

    try:
        info = json.loads(proc.stdout.strip())
    except json.JSONDecodeError:
        return CheckResult(
            category="setup",
            name="domain_membership",
            status="warn",
            message="Unable to parse domain membership response",
        )

    in_domain = bool(info.get("part_of_domain"))
    domain = str(info.get("domain") or "").strip() or "WORKGROUP"

    if in_domain:
        return CheckResult(
            category="setup",
            name="domain_membership",
            status="pass",
            metric_value=domain,
            message=f"Station joined to domain: {domain}",
            details={"part_of_domain": True, "domain": domain},
        )

    return CheckResult(
        category="setup",
        name="domain_membership",
        status="warn",
        metric_value=domain,
        message=f"Station is not joined to a domain (current: {domain})",
        details={"part_of_domain": False, "domain": domain},
    )


def _check_default_printer() -> CheckResult:
    if platform.system() != "Windows":
        return CheckResult(
            category="setup",
            name="default_printer",
            status="skip",
            message="Windows-only check skipped on non-Windows host",
        )

    ps_cmd = (
        "$p = Get-CimInstance Win32_Printer -Filter 'Default=True' -ErrorAction SilentlyContinue | Select-Object -First 1; "
        "if ($null -eq $p) { '' } else { [string]$p.Name }"
    )
    proc = run_subprocess_safe(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
        timeout_sec=8.0,
    )
    if proc.returncode != 0:
        return CheckResult(
            category="setup",
            name="default_printer",
            status="warn",
            message="Could not query default printer",
        )

    name = proc.stdout.strip()
    if not name:
        return CheckResult(
            category="setup",
            name="default_printer",
            status="warn",
            message="No default printer configured for this user profile",
        )

    return CheckResult(
        category="setup",
        name="default_printer",
        status="pass",
        metric_value=name,
        message=f"Default printer configured: {name}",
        details={"default_printer": name},
    )


def run_setup_checks() -> list[CheckResult]:
    """Run post-imaging / new workstation delivery checklist checks."""
    return [
        run_check_safely("setup", "domain_membership", _check_domain_membership),
        run_check_safely("setup", "default_printer", _check_default_printer),
    ]
