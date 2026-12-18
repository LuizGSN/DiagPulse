"""Batch synchronizer from a reports folder (e.g., SMB share) to JaReiniciou API."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import requests

from jareiniciou.uploader import UploadError

REQUIRED_TOP_KEYS = {"schema_version", "report_id", "collected_at", "host", "summary", "checks"}


@dataclass(slots=True)
class SyncStats:
    """Counters and diagnostic messages from a sync run."""

    scanned: int = 0
    already_synced: int = 0
    uploaded: int = 0
    deduplicated: int = 0
    conflicts: int = 0
    skipped_invalid: int = 0
    errors: int = 0
    messages: list[str] = field(default_factory=list)


def _load_synced_ids(state_file: Path | None) -> set[str]:
    if state_file is None or not state_file.is_file():
        return set()
    try:
        data = json.loads(state_file.read_text(encoding="utf-8-sig"))
        ids = data.get("synced_report_ids", []) if isinstance(data, dict) else []
        return {str(item) for item in ids if isinstance(item, str) and item}
    except (OSError, json.JSONDecodeError):
        return set()


def _save_synced_ids(state_file: Path | None, synced_ids: set[str]) -> None:
    if state_file is None:
        return
    state_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {"synced_report_ids": sorted(synced_ids)}
    state_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def sync_directory(
    source_dir: Path,
    server_url: str,
    api_key: str,
    state_file: Path | None = None,
    timeout_sec: float = 10.0,
) -> SyncStats:
    """Scan source_dir recursively for JaReiniciou JSON reports and upload new ones."""
    if not api_key or not api_key.strip():
        raise UploadError("API key is required for sync (--api-key or JAREINICIOU_API_KEY)")

    if not source_dir.is_dir():
        raise UploadError(f"Source directory not found: {source_dir}")

    endpoint = f"{server_url.rstrip('/')}/api/v1/reports/ingest"
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": api_key.strip(),
    }

    synced_ids = _load_synced_ids(state_file)
    stats = SyncStats()

    for json_file in sorted(source_dir.rglob("*.json")):
        if json_file.name.startswith(".") or (state_file and json_file.resolve() == state_file.resolve()):
            continue

        stats.scanned += 1
        try:
            rel_name = str(json_file.relative_to(source_dir))
        except ValueError:
            rel_name = json_file.name

        try:
            payload = json.loads(json_file.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            stats.skipped_invalid += 1
            stats.messages.append(f"[SKIP] {rel_name}: invalid JSON ({exc})")
            continue

        if not isinstance(payload, dict) or not REQUIRED_TOP_KEYS.issubset(payload.keys()):
            stats.skipped_invalid += 1
            stats.messages.append(f"[SKIP] {rel_name}: not a JaReiniciou report payload")
            continue

        report_id = str(payload.get("report_id") or "").strip()
        if not report_id:
            stats.skipped_invalid += 1
            stats.messages.append(f"[SKIP] {rel_name}: missing report_id")
            continue

        if report_id in synced_ids:
            stats.already_synced += 1
            continue

        try:
            response = requests.post(
                endpoint,
                json=payload,
                headers=headers,
                timeout=timeout_sec,
            )
        except requests.RequestException as exc:
            stats.errors += 1
            stats.messages.append(f"[ERROR] {rel_name}: network failure ({exc})")
            continue

        if response.status_code == 201:
            stats.uploaded += 1
            synced_ids.add(report_id)
            stats.messages.append(f"[OK] {rel_name}: uploaded")
        elif response.status_code == 200:
            stats.deduplicated += 1
            synced_ids.add(report_id)
            stats.messages.append(f"[DUP] {rel_name}: already present on server")
        elif response.status_code in (401, 403):
            _save_synced_ids(state_file, synced_ids)
            raise UploadError("Authentication failed: invalid or revoked API key")
        elif response.status_code == 409:
            stats.conflicts += 1
            try:
                err_msg = str(response.json().get("error") or response.text[:200])
            except ValueError:
                err_msg = response.text[:200]
            stats.messages.append(f"[CONFLICT 409] {rel_name}: {err_msg}")
        else:
            stats.errors += 1
            stats.messages.append(f"[ERROR {response.status_code}] {rel_name}: {response.text[:200]}")

    _save_synced_ids(state_file, synced_ids)
    return stats
