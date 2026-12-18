"""Tests for unit subfolder hierarchy, Guiche filename format, and per-machine overwrite."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from jareiniciou.output_layout import (
    build_report_basename,
    remove_previous_reports_for_machine,
    resolve_report_output_dir,
)


def test_resolve_output_dir_splits_matriz_ti_station(tmp_path: Path) -> None:
    assert resolve_report_output_dir(tmp_path, "MATRIZ-TI-01") == tmp_path / "MATRIZ" / "TI"
    assert resolve_report_output_dir(tmp_path, "CAMBEBA-ATD-01") == tmp_path / "CAMBEBA" / "ATD"
    assert resolve_report_output_dir(tmp_path, "RECEP-01") == tmp_path / "RECEP"
    assert resolve_report_output_dir(tmp_path, "MATRIZ-TI") == tmp_path / "MATRIZ" / "TI"
    assert resolve_report_output_dir(tmp_path, "TI") == tmp_path / "TI"
    assert resolve_report_output_dir(tmp_path, None) == tmp_path


def test_build_report_basename_uses_guiche_date_format() -> None:
    dt = datetime(2026, 12, 18, 14, 26)
    assert build_report_basename("ER000861", unit_code="CAMBEBA-ATD-01", now=dt) == "Guichê 01 - 18-12-2026"
    assert build_report_basename("ER008816", unit_code="MATRIZ-TI-02", now=dt) == "Guichê 02 - 18-12-2026"
    assert build_report_basename("PC/01:TEST", unit_code="MATRIZ-TI", now=dt) == "JAREINICIOU(PC_01_TEST) - 18-12-2026"


def test_remove_previous_reports_only_deletes_same_machine_id(tmp_path: Path) -> None:
    folder = tmp_path / "CAMBEBA" / "ATD"
    folder.mkdir(parents=True)

    old_same_json = folder / "Guichê 01 - 17-12-2026.json"
    old_same_html = folder / "Guichê 01 - 17-12-2026.html"
    other_json = folder / "Guichê 02 - 17-12-2026.json"
    other_html = folder / "Guichê 02 - 17-12-2026.html"
    new_same_json = folder / "Guichê 01 - 18-12-2026.json"

    old_same_json.write_text(json.dumps({"host": {"machine_id": "MID-SAME"}}), encoding="utf-8")
    old_same_html.write_text("<html>old</html>", encoding="utf-8")
    other_json.write_text(json.dumps({"host": {"machine_id": "MID-OTHER"}}), encoding="utf-8")
    other_html.write_text("<html>other</html>", encoding="utf-8")

    removed = remove_previous_reports_for_machine(tmp_path, "MID-SAME", new_same_json)
    assert len(removed) == 2
    assert not old_same_json.exists()
    assert not old_same_html.exists()
    assert other_json.exists()
    assert other_html.exists()
