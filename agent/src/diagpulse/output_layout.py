"""Output directory layout and clean filename formatting."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

UNSAFE_FILENAME_CHARS_RE = re.compile(r'[\\/:*?"<>|\s]+')
SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9]+$")


def resolve_report_output_dir(base_out_dir: Path, unit_code: str | None) -> Path:
    """Resolve nested unit subfolders from unit_code (e.g. MATRIZ-TI-01 -> MATRIZ/TI)."""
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


def build_report_basename(hostname: str, now: datetime | None = None) -> str:
    """Build clean readable filename: DIAGPULSE(HOSTNAME)_YYYYMMDD-HHMM."""
    safe_host = UNSAFE_FILENAME_CHARS_RE.sub("_", hostname.strip()) or "UNKNOWN"
    ts = (now or datetime.now()).strftime("%Y%m%d-%H%M")
    return f"DIAGPULSE({safe_host})_{ts}"
