import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Check, Copy } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { api, ApiError } from '../services/api';
import type { ReportDetailResponse } from '../types/api';

export function ReportDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<ReportDetailResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    setError(null);
    api
      .getReportDetail(id)
      .then(setData)
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Erro ao carregar detalhes.'))
      .finally(() => setLoading(false));
  }, [id]);

  const copyTicketSummary = async () => {
    if (!data) return;
    const { report, checks } = data;
    const issues = checks.filter((c) => c.status === 'warn' || c.status === 'fail');
    const lines = [
      `[JáReiniciou?] Evidência Técnica - ${report.hostname}`,
      `Unidade: ${report.unit_code || 'N/A'} | Coleta: ${new Date(report.collected_at).toLocaleString('pt-BR')}`,
      `Health Score: ${report.health_score}/100 (${report.overall_status.toUpperCase()})`,
      `Sistema: ${report.os_name} ${report.os_version} (${report.architecture || '-'})`,
      '',
      issues.length > 0 ? 'Ocorrências detectadas:' : 'Nenhuma anomalia detectada.',
      ...issues.map((c) => `- [${c.status.toUpperCase()}] ${c.category}/${c.check_name}: ${c.message}`),
    ];

    await navigator.clipboard.writeText(lines.join('\n'));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (loading) return <div className="card">Carregando diagnóstico...</div>;
  if (error) return <div className="error-banner">{error}</div>;
  if (!data) return null;

  const { report, checks, hostHistory } = data;

  return (
    <div>
      <div className="page-header">
        <div>
          <Link to="/reports" style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', color: 'var(--accent)', fontSize: '0.88rem', marginBottom: '6px' }}>
            <ArrowLeft size={15} /> Voltar aos diagnósticos
          </Link>
          <h1 className="page-title">{report.hostname}</h1>
          <p className="page-subtitle">
            {report.machine_id ? `ID Físico: ${report.machine_id} · ` : ''}
            Unidade: {report.unit_code || 'N/A'} · Coleta: {new Date(report.collected_at).toLocaleString('pt-BR')} · Sanitizado:{' '}
            {report.sanitized ? 'Sim' : 'Não'}
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div style={{ textAlign: 'right' }}>
            <div style={{ fontSize: '1.6rem', fontWeight: 700 }}>{report.health_score}/100</div>
            <StatusBadge status={report.overall_status} />
          </div>
          <button type="button" className="btn btn-primary" onClick={copyTicketSummary}>
            {copied ? <Check size={16} /> : <Copy size={16} />}
            <span>{copied ? 'Copiado!' : 'Copiar para Chamado'}</span>
          </button>
        </div>
      </div>

      <div className="card" style={{ marginBottom: '18px' }}>
        <h3 style={{ marginTop: 0, marginBottom: '12px', fontSize: '1rem' }}>Verificações Executadas ({checks.length})</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Categoria</th>
                <th>Check</th>
                <th>Status</th>
                <th>Métrica</th>
                <th>Resultado</th>
                <th>Duração</th>
              </tr>
            </thead>
            <tbody>
              {checks.map((check) => (
                <tr key={check.id}>
                  <td style={{ textTransform: 'uppercase', fontSize: '0.78rem', fontWeight: 600, color: 'var(--accent)' }}>
                    {check.category}
                  </td>
                  <td>
                    <strong>{check.check_name}</strong>
                  </td>
                  <td>
                    <StatusBadge status={check.status} />
                  </td>
                  <td>{check.metric_value ? `${check.metric_value} ${check.metric_unit || ''}` : '-'}</td>
                  <td>
                    <div>{check.message}</div>
                    {check.details_json && Object.keys(check.details_json).length > 0 && (
                      <details style={{ marginTop: '6px' }}>
                        <summary style={{ cursor: 'pointer', fontSize: '0.8rem', color: 'var(--accent)' }}>
                          Ver JSON técnico
                        </summary>
                        <pre style={{ margin: '6px 0 0', padding: '10px', borderRadius: '8px', background: '#0f172a', color: '#e2e8f0', fontSize: '0.75rem', overflowX: 'auto' }}>
                          {JSON.stringify(check.details_json, null, 2)}
                        </pre>
                      </details>
                    )}
                  </td>
                  <td>{check.duration_ms} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0, marginBottom: '12px', fontSize: '1rem' }}>
          Histórico Recente de {report.hostname}
        </h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Data da Coleta</th>
                <th>Score</th>
                <th>Status</th>
                <th>Ação</th>
              </tr>
            </thead>
            <tbody>
              {hostHistory.map((item) => (
                <tr key={item.id}>
                  <td>{new Date(item.collected_at).toLocaleString('pt-BR')}</td>
                  <td>{item.health_score}/100</td>
                  <td>
                    <StatusBadge status={item.overall_status} />
                  </td>
                  <td>
                    {item.id === report.id ? (
                      <span style={{ color: 'var(--muted)', fontSize: '0.85rem' }}>Atual</span>
                    ) : (
                      <Link to={`/reports/${item.id}`} style={{ color: 'var(--accent)', fontWeight: 600 }}>
                        Comparar
                      </Link>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
