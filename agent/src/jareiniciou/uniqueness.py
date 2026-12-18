"""Nomenclature uniqueness checks across existing reports in an output directory."""

from __future__ import annotations

import json
from pathlib import Path

from jareiniciou.models import DiagnosticReport


class ConflictError(RuntimeError):
    """Raised when hostname or station code is already bound to another physical machine."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def check_identity_conflicts(
    out_dir: Path,
    machine_id: str,
    hostname: str,
    unit_code: str | None,
) -> None:
    """Validate that hostname and unit_code do not belong to a different machine_id."""
    if not out_dir.is_dir():
        return

    current_mid = machine_id.strip()
    current_host = hostname.strip().lower()
    current_unit = unit_code.strip().upper() if unit_code else ""

    for json_file in sorted(out_dir.rglob("*.json")):
        try:
            data = json.loads(json_file.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue

        if not isinstance(data, dict):
            continue

        host_obj = data.get("host")
        if not isinstance(host_obj, dict):
            continue

        existing_mid = str(host_obj.get("machine_id") or "").strip()
        if not existing_mid or existing_mid == current_mid:
            continue

        try:
            rel_label = str(json_file.relative_to(out_dir))
        except ValueError:
            rel_label = json_file.name

        existing_host = str(host_obj.get("hostname") or "").strip()
        if existing_host.lower() == current_host:
            raise ConflictError(
                "HOSTNAME_CONFLICT",
                (
                    f"Conflito de nomenclatura: o hostname '{hostname}' ja pertence "
                    f"a outro computador fisico ({existing_mid}) em '{rel_label}'. "
                    "Altere o nome do computador antes de continuar."
                ),
            )

        existing_unit = str(data.get("unit_code") or "").strip().upper()
        if current_unit and existing_unit == current_unit:
            raise ConflictError(
                "UNIT_CODE_CONFLICT",
                (
                    f"Conflito de nomenclatura: o codigo '{unit_code}' ja pertence "
                    f"a outro computador ({existing_host or existing_mid} / {existing_mid}) "
                    f"em '{rel_label}'. Informe um codigo exclusivo para esta estacao."
                ),
            )


def check_directory_conflicts(out_dir: Path, report: DiagnosticReport) -> None:
    """Validate report uniqueness against existing reports in out_dir."""
    check_identity_conflicts(
        out_dir=out_dir,
        machine_id=report.host.machine_id,
        hostname=report.host.hostname,
        unit_code=report.unit_code,
    )
