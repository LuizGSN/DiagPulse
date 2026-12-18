"""Read-only Windows hardware inventory check (model, serial, CPU, RAM slots, SSD/HDD)."""

from __future__ import annotations

import json
import platform

from jareiniciou.checks.base import run_check_safely, run_subprocess_safe
from jareiniciou.models import CheckResult


def _collect_hardware_inventory() -> CheckResult:
    if platform.system() != "Windows":
        return CheckResult(
            category="hardware",
            name="hardware_inventory",
            status="skip",
            message="Windows-only hardware inventory skipped on non-Windows host",
        )

    ps_cmd = (
        "$cs = Get-CimInstance Win32_ComputerSystem -ErrorAction SilentlyContinue; "
        "$bios = Get-CimInstance Win32_BIOS -ErrorAction SilentlyContinue; "
        "$cpu = Get-CimInstance Win32_Processor -ErrorAction SilentlyContinue | Select-Object -First 1; "
        "$mem = @(Get-CimInstance Win32_PhysicalMemory -ErrorAction SilentlyContinue); "
        "$disks = @(Get-PhysicalDisk -ErrorAction SilentlyContinue | ForEach-Object { "
        "@{ name = $_.FriendlyName; media_type = [string]$_.MediaType; size_gb = [math]::Round($_.Size / 1GB, 1) } }); "
        "$ram_gb = if ($cs.TotalPhysicalMemory) { [math]::Round($cs.TotalPhysicalMemory / 1GB, 1) } else { 0 }; "
        "@{ "
        "manufacturer = [string]$cs.Manufacturer; "
        "model = [string]$cs.Model; "
        "serial_number = [string]$bios.SerialNumber; "
        "cpu = [string]$cpu.Name; "
        "ram_gb = $ram_gb; "
        "ram_modules = $mem.Count; "
        "disks = $disks "
        "} | ConvertTo-Json -Depth 4 -Compress"
    )

    proc = run_subprocess_safe(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
        timeout_sec=12.0,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return CheckResult(
            category="hardware",
            name="hardware_inventory",
            status="warn",
            message="Could not query Windows hardware inventory",
            details={"stderr": proc.stderr.strip()[:250]},
        )

    try:
        info = json.loads(proc.stdout.strip())
    except json.JSONDecodeError:
        return CheckResult(
            category="hardware",
            name="hardware_inventory",
            status="warn",
            message="Unable to parse hardware inventory JSON output",
        )

    manufacturer = str(info.get("manufacturer") or "").strip()
    model = str(info.get("model") or "").strip()
    serial = str(info.get("serial_number") or "").strip() or "N/A"
    cpu = str(info.get("cpu") or "").strip()
    ram_gb = info.get("ram_gb") or 0
    ram_modules = info.get("ram_modules") or 0
    disks = info.get("disks") if isinstance(info.get("disks"), list) else []

    media_types = [str(d.get("media_type") or "").upper() for d in disks if isinstance(d, dict)]
    has_only_hdd = len(media_types) > 0 and all(mt == "HDD" for mt in media_types)

    disk_summary = ", ".join(
        f"{d.get('media_type', 'Disk')} {d.get('size_gb', 0)} GB" for d in disks if isinstance(d, dict)
    ) or "N/A"
    summary_msg = f"{manufacturer} {model} | S/N: {serial} | RAM: {ram_gb} GB ({ram_modules} slot(s)) | {disk_summary}".strip()

    status = "warn" if has_only_hdd else "pass"
    if has_only_hdd:
        summary_msg += " (somente HDD detectado)"

    return CheckResult(
        category="hardware",
        name="hardware_inventory",
        status=status,
        metric_value=f"{ram_gb} GB RAM",
        message=summary_msg,
        details={
            "manufacturer": manufacturer,
            "model": model,
            "serial_number": serial,
            "cpu": cpu,
            "ram_gb": ram_gb,
            "ram_modules": ram_modules,
            "disks": disks,
        },
    )


def run_hardware_checks() -> list[CheckResult]:
    """Run read-only hardware inventory check."""
    return [run_check_safely("hardware", "hardware_inventory", _collect_hardware_inventory)]
