"""Self-contained, XSS-safe offline HTML report generator."""

from __future__ import annotations

import html
import json
from pathlib import Path

from jareiniciou.models import CheckResult, DiagnosticReport

STATUS_COLORS = {
    "healthy": ("#15803d", "#dcfce7"),
    "warning": ("#b45309", "#fef3c7"),
    "critical": ("#b91c1c", "#fee2e2"),
    "pass": ("#15803d", "#dcfce7"),
    "warn": ("#b45309", "#fef3c7"),
    "fail": ("#b91c1c", "#fee2e2"),
    "skip": ("#475569", "#f1f5f9"),
}


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _format_uptime(seconds: int) -> str:
    days, rem = divmod(max(0, seconds), 86400)
    hours, rem = divmod(rem, 3600)
    mins, _ = divmod(rem, 60)
    return f"{days}d {hours}h {mins}m"


def _render_check_row(check: CheckResult) -> str:
    fg, bg = STATUS_COLORS.get(check.status, ("#334155", "#f1f5f9"))
    metric_text = (
        f"{_esc(check.metric_value)} {_esc(check.metric_unit or '')}".strip()
        if check.metric_value is not None
        else "-"
    )
    details_pretty = ""
    if check.details:
        raw_details = json.dumps(check.details, ensure_ascii=False, indent=2)
        details_pretty = f"<details><summary>Detalhes</summary><pre>{_esc(raw_details)}</pre></details>"

    return (
        "<tr>"
        f"<td><span class='cat'>{_esc(check.category)}</span></td>"
        f"<td><strong>{_esc(check.name)}</strong></td>"
        f"<td><span class='badge' style='color:{fg};background:{bg};'>{_esc(check.status.upper())}</span></td>"
        f"<td>{_esc(metric_text)}</td>"
        f"<td>{_esc(check.message)}{details_pretty}</td>"
        f"<td>{_esc(check.duration_ms)} ms</td>"
        "</tr>"
    )


def render_html_report(report: DiagnosticReport) -> str:
    """Render a standalone printable HTML document from a DiagnosticReport."""
    overall_fg, overall_bg = STATUS_COLORS.get(report.summary.overall_status, ("#334155", "#f1f5f9"))
    rows_html = "\n".join(_render_check_row(c) for c in report.checks)

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>JáReiniciou? - Relatório {_esc(report.host.hostname)}</title>
  <style>
    :root {{
      --bg: #f8fafc;
      --card: #ffffff;
      --text: #0f172a;
      --muted: #475569;
      --border: #e2e8f0;
      --accent: #0284c7;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 24px;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    .container {{ max-width: 1080px; margin: 0 auto; }}
    .header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 16px;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 20px 24px;
      margin-bottom: 16px;
    }}
    h1 {{ margin: 0 0 4px; font-size: 1.4rem; }}
    .subtitle {{ color: var(--muted); font-size: 0.9rem; margin: 0; }}
    .score-box {{ text-align: right; }}
    .score {{ font-size: 2rem; font-weight: 700; color: {overall_fg}; line-height: 1; }}
    .badge {{
      display: inline-block;
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 0.75rem;
      font-weight: 700;
      letter-spacing: 0.03em;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 12px;
      margin-bottom: 16px;
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
    }}
    .card-label {{ font-size: 0.78rem; color: var(--muted); text-transform: uppercase; }}
    .card-val {{ font-size: 1.1rem; font-weight: 600; margin-top: 4px; }}
    table {{
      width: 100%;
      border-collapse: collapse;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      overflow: hidden;
    }}
    th, td {{
      padding: 12px 14px;
      border-bottom: 1px solid var(--border);
      text-align: left;
      vertical-align: top;
      font-size: 0.9rem;
    }}
    th {{ background: #f1f5f9; font-size: 0.8rem; text-transform: uppercase; color: var(--muted); }}
    .cat {{
      text-transform: uppercase;
      font-size: 0.75rem;
      font-weight: 600;
      color: var(--accent);
    }}
    details {{ margin-top: 6px; }}
    summary {{ cursor: pointer; color: var(--accent); font-size: 0.8rem; }}
    pre {{
      margin: 6px 0 0;
      padding: 10px;
      background: #0f172a;
      color: #e2e8f0;
      border-radius: 8px;
      font-size: 0.75rem;
      overflow-x: auto;
    }}
    .footer {{ margin-top: 14px; font-size: 0.8rem; color: var(--muted); text-align: center; }}
    @media print {{
      body {{ background: #fff; padding: 0; }}
      details {{ display: none; }}
    }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div>
        <h1>JáReiniciou? — Relatório de Diagnóstico</h1>
        <p class="subtitle">
          Estação: <strong>{_esc(report.host.hostname)}</strong> |
          ID Físico: <strong>{_esc(report.host.machine_id)}</strong> |
          Unidade/Código: <strong>{_esc(report.unit_code or "N/A")}</strong> |
          Coleta (UTC): {_esc(report.collected_at)} |
          Sanitizado: {_esc("Sim" if report.sanitized else "Não")}
        </p>
      </div>
      <div class="score-box">
        <div class="score">{_esc(report.summary.health_score)}/100</div>
        <span class="badge" style="color:{overall_fg};background:{overall_bg};">
          {_esc(report.summary.overall_status.upper())}
        </span>
      </div>
    </div>

    <div class="grid">
      <div class="card">
        <div class="card-label">Sistema Operacional</div>
        <div class="card-val">{_esc(report.host.os_name)} ({_esc(report.host.architecture)})</div>
      </div>
      <div class="card">
        <div class="card-label">Uptime</div>
        <div class="card-val">{_esc(_format_uptime(report.host.uptime_seconds))}</div>
      </div>
      <div class="card">
        <div class="card-label">Resumo dos Checks</div>
        <div class="card-val">
          {_esc(report.summary.passed)} OK · {_esc(report.summary.warnings)} Alerta · {_esc(report.summary.failed)} Falha
        </div>
      </div>
      <div class="card">
        <div class="card-label">ID do Relatório</div>
        <div class="card-val" style="font-size:0.82rem;">{_esc(report.report_id)}</div>
      </div>
    </div>

    <table>
      <thead>
        <tr>
          <th>Categoria</th>
          <th>Verificação</th>
          <th>Status</th>
          <th>Métrica</th>
          <th>Resultado</th>
          <th>Tempo</th>
        </tr>
      </thead>
      <tbody>
        {rows_html}
      </tbody>
    </table>

    <div class="footer">
      Gerado por JáReiniciou? (JáReiniciou? Agent v1.0.0 · Schema {_esc(report.schema_version)}) · Modo Somente Leitura
    </div>
  </div>
</body>
</html>
"""


def write_html_report(report: DiagnosticReport, output_path: Path) -> Path:
    """Write standalone HTML report to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_html_report(report), encoding="utf-8")
    return output_path
