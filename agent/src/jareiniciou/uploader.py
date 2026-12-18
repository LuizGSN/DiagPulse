"""HTTPS/HTTP report uploader using X-API-Key authentication."""

from __future__ import annotations

import requests

from jareiniciou.models import DiagnosticReport


class UploadError(RuntimeError):
    """Raised when uploading a diagnostic report to the backend fails."""


class ConflictUploadError(UploadError):
    """Raised when the backend rejects a report with 409 Conflict."""


def upload_report(
    report: DiagnosticReport,
    server_url: str,
    api_key: str,
    timeout_sec: float = 10.0,
) -> dict[str, object]:
    """Send report payload to JaReiniciou backend ingest endpoint."""
    if not api_key or not api_key.strip():
        raise UploadError("API key is required for upload (--api-key or JAREINICIOU_API_KEY)")

    endpoint = f"{server_url.rstrip('/')}/api/v1/reports/ingest"
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": api_key.strip(),
    }

    try:
        response = requests.post(
            endpoint,
            json=report.to_dict(),
            headers=headers,
            timeout=timeout_sec,
        )
    except requests.RequestException as exc:
        raise UploadError(f"Network error uploading report to {endpoint}: {exc}") from exc

    if response.status_code in (200, 201):
        try:
            return dict(response.json())
        except ValueError:
            return {"status": "ingested"}

    if response.status_code in (401, 403):
        raise UploadError("Authentication failed: invalid or revoked API key")

    if response.status_code == 409:
        try:
            err_msg = str(response.json().get("error") or response.text[:300])
        except ValueError:
            err_msg = response.text[:300]
        raise ConflictUploadError(err_msg)

    raise UploadError(f"Server rejected report ({response.status_code}): {response.text[:300]}")
