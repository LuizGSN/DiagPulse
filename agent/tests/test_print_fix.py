"""Unit tests for Print Spooler reset and orphan printer driver cleanup."""

from __future__ import annotations

from pathlib import Path

import pytest

from jareiniciou.cli import main
from jareiniciou.print_fix import (
    PrintCleanupResult,
    clean_orphan_printer_drivers,
    find_unused_drivers,
    fix_print_spooler,
)


def test_fix_print_spooler_clears_stuck_files_and_restarts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spl = tmp_path / "00001.SPL"
    shd = tmp_path / "00001.SHD"
    spl.write_bytes(b"a" * 512)
    shd.write_bytes(b"b" * 256)

    actions: list[str] = []
    monkeypatch.setattr("jareiniciou.print_fix.platform.system", lambda: "Windows")
    monkeypatch.setattr(
        "jareiniciou.print_fix._set_spooler_state",
        lambda action: (actions.append(action) or True, ""),
    )
    monkeypatch.setattr("jareiniciou.print_fix._get_spooler_status", lambda: "running")

    res = fix_print_spooler(spool_dir=tmp_path)
    assert actions == ["stop", "start"]
    assert res.stopped_ok is True
    assert res.started_ok is True
    assert res.final_status == "running"
    assert res.files_removed == 2
    assert res.bytes_freed == 768
    assert not spl.exists()
    assert not shd.exists()


def test_find_unused_drivers_protects_in_use_and_windows_builtin_drivers() -> None:
    printers = [
        {"Name": "Recepcao", "DriverName": "Samsung M337x Series", "PrinterStatus": 0},
        {"Name": "Etiqueta", "DriverName": "ZDesigner GK420t", "PrinterStatus": 2},
    ]
    drivers = [
        {"Name": "Samsung M337x Series"},
        {"Name": "ZDesigner GK420t"},
        {"Name": "Microsoft Print To PDF"},
        {"Name": "Send to Microsoft OneNote 15 Driver"},
        {"Name": "Old HP LaserJet 1020"},
    ]

    unused, flagged = find_unused_drivers(printers, drivers)
    assert unused == ["Old HP LaserJet 1020"]
    assert flagged == ["Etiqueta"]


def test_clean_orphan_printer_drivers_dry_run_and_apply(monkeypatch: pytest.MonkeyPatch) -> None:
    removed: list[str] = []
    monkeypatch.setattr("jareiniciou.print_fix.platform.system", lambda: "Windows")
    monkeypatch.setattr(
        "jareiniciou.print_fix._query_printers_and_drivers",
        lambda: (
            [{"Name": "Active", "DriverName": "Used Driver", "PrinterStatus": 0}],
            [{"Name": "Used Driver"}, {"Name": "Orphan Driver"}],
            "",
        ),
    )
    monkeypatch.setattr(
        "jareiniciou.print_fix._remove_printer_driver",
        lambda name: (removed.append(name) or True),
    )

    preview = clean_orphan_printer_drivers(dry_run=True)
    assert preview.unused_drivers == ["Orphan Driver"]
    assert removed == []

    applied = clean_orphan_printer_drivers(dry_run=False)
    assert applied.removed_drivers == ["Orphan Driver"]
    assert removed == ["Orphan Driver"]


def test_cli_clean_print_drivers_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "jareiniciou.cli.clean_orphan_printer_drivers",
        lambda dry_run=True: PrintCleanupResult(
            dry_run=dry_run,
            unused_drivers=["Old Driver"],
            flagged_printers=["Broken Printer"],
        ),
    )
    assert main(["clean-print-drivers", "--dry-run"]) == 0
