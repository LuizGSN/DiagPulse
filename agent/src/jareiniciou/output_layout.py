"""Output directory layout, clean filename formatting, and per-machine overwrite helper."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

UNSAFE_FILENAME_CHARS_RE = re.compile(r'[\\/:*?"<>|\s]+')
SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9]+$")


def resolve_report_output_dir(base_out_dir: Path, unit_code: str | None) -> Path:
    """Resolve nested unit subfolders from unit_code (e.g. CAMBEBA-ATD-01 -> CAMBEBA/ATD)."""
    if not unit_code or not unit_code.strip():
        return base_out_dir

    parts = [p for p in re.split(r"[-_]+", unit_code.strip().upper()) if p]
    if not parts:
        return base_out_dir

    if len(parts) >= 2 and parts[-1].isdigit():
        folder_parts = parts[:-1]
    else:
        folder_parts = parts

    folder_parts = [p for p in folder_parts[:3] if SAFE_SEGMENT_RE.fullmatch(p)]
    if not folder_parts:
        return base_out_dir

    target = base_out_dir.joinpath(*folder_parts)
    base_resolved = base_out_dir.resolve()
    target_resolved = target.resolve()
    if not target_resolved.is_relative_to(base_resolved):
        raise ValueError("Resolved output path escapes base output directory")
    return target


def build_report_basename(
    hostname: str,
    unit_code: str | None = None,
    now: datetime | None = None,
) -> str:
    """Build clean filename: 'Guichê 01 - DD-MM-YYYY' when unit_code ends with a number."""
    date_str = (now or datetime.now()).strftime("%d-%m-%Y")

    if unit_code and unit_code.strip():
        parts = [p for p in re.split(r"[-_]+", unit_code.strip().upper()) if p]
        if len(parts) >= 2 and parts[-1].isdigit():
            return f"Guichê {parts[-1]} - {date_str}"

    safe_host = UNSAFE_FILENAME_CHARS_RE.sub("_", hostname.strip()) or "UNKNOWN"
    return f"JAREINICIOU({safe_host}) - {date_str}"


def remove_previous_reports_for_machine(
    out_dir: Path,
    machine_id: str,
    keep_json_path: Path,
) -> list[Path]:
    """Delete older JSON/HTML report pairs belonging to the same machine_id so only one remains."""
    if not out_dir.is_dir() or not machine_id:
        return []

    removed: list[Path] = []
    keep_resolved = keep_json_path.resolve()

    for json_file in sorted(out_dir.rglob("*.json")):
        try:
            if json_file.resolve() == keep_resolved:
                continue
            data = json.loads(json_file.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue

        if not isinstance(data, dict):
            continue
        host_obj = data.get("host")
        if not isinstance(host_obj, dict):
            continue
        existing_mid = str(host_obj.get("machine_id") or "").strip()
        if existing_mid != machine_id:
            continue

        html_sibling = json_file.with_suffix(".html")
        for candidate in (json_file, html_sibling):
            if candidate.is_file():
                try:
                    candidate.unlink()
                    removed.append(candidate)
                except OSError:
                    continue

    return removed
