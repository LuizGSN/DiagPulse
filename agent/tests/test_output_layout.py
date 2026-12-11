"""Tests for unit subfolder hierarchy and clean report filenames."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from diagpulse.output_layout import build_report_basename, resolve_report_output_dir


def test_resolve_output_dir_splits_matriz_ti_station(tmp_path: Path) -> None:
    assert resolve_report_output_dir(tmp_path, "MATRIZ-TI-01") == tmp_path / "MATRIZ" / "TI"
    assert resolve_report_output_dir(tmp_path, "ALDEOTA-RECEP-02") == tmp_path / "ALDEOTA" / "RECEP"
    assert resolve_report_output_dir(tmp_path, "RECEP-01") == tmp_path / "RECEP"
    assert resolve_report_output_dir(tmp_path, "MATRIZ-TI") == tmp_path / "MATRIZ" / "TI"
    assert resolve_report_output_dir(tmp_path, "TI") == tmp_path / "TI"
    assert resolve_report_output_dir(tmp_path, None) == tmp_path


def test_build_report_basename_uses_clean_format() -> None:
    dt = datetime(2026, 12, 11, 14, 26)
    assert build_report_basename("ER006217", now=dt) == "DIAGPULSE(ER006217)_20261211-1426"
    assert build_report_basename("PC/01:TEST", now=dt) == "DIAGPULSE(PC_01_TEST)_20261211-1426"
