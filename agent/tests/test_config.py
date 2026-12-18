"""Unit tests for JaReiniciou configuration validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from jareiniciou.config import ConfigError, load_config, validate_unit_code


def test_default_config_is_valid() -> None:
    cfg = load_config(None)
    assert cfg.disk_warn_free_percent == 15.0
    assert cfg.disk_critical_free_percent == 5.0
    assert cfg.check_print_spooler is True


def test_rejects_command_injection_in_dns_target(tmp_path: Path) -> None:
    bad_cfg = tmp_path / "bad.json"
    bad_cfg.write_text(json.dumps({"dns_targets": ["google.com; whoami"]}), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(bad_cfg)


def test_rejects_invalid_disk_threshold_order(tmp_path: Path) -> None:
    bad_cfg = tmp_path / "bad_disk.json"
    bad_cfg.write_text(
        json.dumps({"disk_warn_free_percent": 10, "disk_critical_free_percent": 20}),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        load_config(bad_cfg)


def test_rejects_invalid_server_scheme(tmp_path: Path) -> None:
    bad_cfg = tmp_path / "bad_url.json"
    bad_cfg.write_text(json.dumps({"server_url": "ftp://example.com"}), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(bad_cfg)


def test_validate_unit_code_normalizes_uppercase() -> None:
    assert validate_unit_code(" recep-01 ") == "RECEP-01"
    with pytest.raises(ConfigError):
        validate_unit_code("invalid unit!")
