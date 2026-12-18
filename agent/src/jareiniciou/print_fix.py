"""Safe Windows Print Spooler reset and unused/orphan printer driver cleanup."""

from __future__ import annotations

import json
import os
import platform
from dataclasses import dataclass, field
from pathlib import Path

import psutil

from jareiniciou.checks.base import run_subprocess_safe

PROTECTED_DRIVER_KEYWORDS = (
    "microsoft print to pdf",
    "microsoft xps document writer",
    "send to microsoft onenote",
    "microsoft shared fax driver",
    "generic / text only",
    "microsoft enhanced point and print",
    "remote desktop easy print",
    "microsoft ipp class driver",
    "microsoft virtual print class driver",
    "universal print class driver",
)


@dataclass(slots=True)
class SpoolerFixResult:
    """Result of stopping Print Spooler, clearing stuck jobs, and restarting."""

    stopped_ok: bool
    started_ok: bool
    final_status: str
    files_removed: int = 0
    bytes_freed: int = 0
    skipped_locked: int = 0
    message: str = ""


@dataclass(slots=True)
class PrintCleanupResult:
    """Result of inspecting or removing orphan printer drivers."""

    dry_run: bool
    unused_drivers: list[str] = field(default_factory=list)
    removed_drivers: list[str] = field(default_factory=list)
    failed_drivers: list[str] = field(default_factory=list)
    flagged_printers: list[str] = field(default_factory=list)
    message: str = ""


def _default_spool_dir() -> Path:
    windir = os.environ.get("WINDIR", r"C:\Windows")
    return Path(windir) / "System32" / "spool" / "PRINTERS"


def _set_spooler_state(action: str) -> tuple[bool, str]:
    cmd = (
        "Stop-Service -Name Spooler -Force -ErrorAction Stop"
        if action == "stop"
        else "Start-Service -Name Spooler -ErrorAction Stop"
    )
    proc = run_subprocess_safe(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
        timeout_sec=15.0,
    )
    if proc.returncode == 0:
        return True, ""
    err = (proc.stderr or proc.stdout or "").strip()
    return False, err.splitlines()[-1] if err else f"Falha ao executar {action} no Spooler."


def _get_spooler_status() -> str:
    try:
        info = psutil.win_service_get("Spooler").as_dict()
        return str(info.get("status", "unknown")).lower()
    except Exception:  # noqa: BLE001
        return "unknown"


def fix_print_spooler(spool_dir: Path | None = None) -> SpoolerFixResult:
    """Stop Print Spooler, delete queued files in spool\\PRINTERS, and restart service."""
    if platform.system() != "Windows":
        return SpoolerFixResult(
            stopped_ok=False,
            started_ok=False,
            final_status="skipped",
            message="Comando disponivel apenas no Windows.",
        )

    stopped_ok, stop_err = _set_spooler_state("stop")
    if not stopped_ok:
        return SpoolerFixResult(
            stopped_ok=False,
            started_ok=False,
            final_status=_get_spooler_status(),
            message=f"Nao foi possivel parar o Spooler (execute como administrador): {stop_err}",
        )

    target_dir = spool_dir or _default_spool_dir()
    files_removed = 0
    bytes_freed = 0
    skipped_locked = 0

    if target_dir.is_dir():
        for entry in target_dir.iterdir():
            try:
                if entry.is_symlink() or not entry.is_file():
                    continue
                size = entry.stat().st_size
                entry.unlink()
                files_removed += 1
                bytes_freed += size
            except OSError:
                skipped_locked += 1

    started_ok, start_err = _set_spooler_state("start")
    final_status = _get_spooler_status()

    if not started_ok:
        msg = f"Arquivos removidos: {files_removed}, mas falhou ao reiniciar Spooler: {start_err}"
    else:
        msg = (
            f"Spooler reiniciado ({final_status}). "
            f"Arquivos removidos: {files_removed}, em uso/ignorados: {skipped_locked}."
        )

    return SpoolerFixResult(
        stopped_ok=True,
        started_ok=started_ok,
        final_status=final_status,
        files_removed=files_removed,
        bytes_freed=bytes_freed,
        skipped_locked=skipped_locked,
        message=msg,
    )


def find_unused_drivers(
    installed_printers: list[dict[str, object]],
    installed_drivers: list[dict[str, object]],
) -> tuple[list[str], list[str]]:
    """Return (unused_driver_names, flagged_printer_names) excluding protected Windows drivers."""
    used_drivers: set[str] = set()
    flagged_printers: list[str] = []

    for printer in installed_printers:
        drv = str(printer.get("DriverName") or "").strip().lower()
        if drv:
            used_drivers.add(drv)
        status_val = printer.get("PrinterStatus")
        name = str(printer.get("Name") or "unknown").strip()
        is_problem = (
            isinstance(status_val, int) and (status_val & (1 | 2 | 4 | 8 | 16 | 64 | 128 | 262144)) != 0
        ) or (
            isinstance(status_val, str)
            and status_val.lower() not in ("normal", "idle", "printing", "serverunknown", "0", "3")
        )
        if is_problem:
            flagged_printers.append(name)

    unused: list[str] = []
    seen: set[str] = set()
    for driver in installed_drivers:
        drv_name = str(driver.get("Name") or "").strip()
        if not drv_name:
            continue
        low = drv_name.lower()
        if low in used_drivers or low in seen:
            continue
        if any(keyword in low for keyword in PROTECTED_DRIVER_KEYWORDS):
            continue
        seen.add(low)
        unused.append(drv_name)

    return sorted(unused), sorted(flagged_printers)


def _query_printers_and_drivers() -> tuple[list[dict[str, object]], list[dict[str, object]], str]:
    ps_cmd = (
        "$p = @(Get-Printer -ErrorAction SilentlyContinue | Select-Object Name, DriverName, PrinterStatus); "
        "$d = @(Get-PrinterDriver -ErrorAction SilentlyContinue | Select-Object Name); "
        "@{ printers = $p; drivers = $d } | ConvertTo-Json -Depth 4 -Compress"
    )
    proc = run_subprocess_safe(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
        timeout_sec=12.0,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        err = (proc.stderr or proc.stdout or "").strip()
        return [], [], err.splitlines()[-1] if err else "Nao foi possivel consultar impressoras/drivers."

    try:
        data = json.loads(proc.stdout.strip())
    except json.JSONDecodeError:
        return [], [], "Falha ao interpretar retorno JSON de impressoras/drivers."

    printers = data.get("printers") if isinstance(data.get("printers"), list) else []
    drivers = data.get("drivers") if isinstance(data.get("drivers"), list) else []
    return printers, drivers, ""


def _remove_printer_driver(driver_name: str) -> bool:
    escaped_name = driver_name.replace("'", "''")
    cmd = f"Remove-PrinterDriver -Name '{escaped_name}' -ErrorAction Stop"
    proc = run_subprocess_safe(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
        timeout_sec=15.0,
    )
    return proc.returncode == 0


def clean_orphan_printer_drivers(dry_run: bool = True) -> PrintCleanupResult:
    """List or remove unused printer drivers (skipping protected Microsoft drivers)."""
    if platform.system() != "Windows":
        return PrintCleanupResult(
            dry_run=dry_run,
            message="Comando disponivel apenas no Windows.",
        )

    printers, drivers, err = _query_printers_and_drivers()
    if err:
        return PrintCleanupResult(dry_run=dry_run, message=err)

    unused, flagged = find_unused_drivers(printers, drivers)
    result = PrintCleanupResult(
        dry_run=dry_run,
        unused_drivers=unused,
        flagged_printers=flagged,
    )

    if dry_run or not unused:
        return result

    for drv_name in unused:
        if _remove_printer_driver(drv_name):
            result.removed_drivers.append(drv_name)
        else:
            result.failed_drivers.append(drv_name)

    return result
