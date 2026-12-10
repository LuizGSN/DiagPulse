import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, CheckCircle2, Monitor, ShieldAlert } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { api, ApiError } from '../services/api';
import type { AnalyticsOverview } from '../types/api';

export function OverviewPage() {
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [days, setDays] = useState(14);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    setError(null);
    api
      .getOverview(days)
      .then(setData)
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Erro ao carregar analytics.'))
      .finally(() => setLoading(false));
  }, [days]);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Visão Geral Operacional</h1>
          <p className="page-subtitle">Saúde das estações, falhas recorrentes e pontos de atenção do suporte</p>
        </div>
        <select className="select" value={days} onChange={(e) => setDays(Number(e.target.value))}>
          <option value={7}>Últimos 7 dias</option>
          <option value={14}>Últimos 14 dias</option>
          <option value={30}>Últimos 30 dias</option>
        </select>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {loading && <div className="card">Carregando indicadores...</div>}

      {!loading && data && (
        <>
          <div className="kpi-grid">
            <div className="card">
              <div className="kpi-label" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <Monitor size={15} /> Estações Monitoradas
              </div>
              <div className="kpi-value">{data.kpis.total_hosts}</div>
              <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: '4px' }}>
                {data.kpis.total_reports} coletas no período
              </div>
            </div>

            <div className="card">
              <div className="kpi-label" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <CheckCircle2 size={15} color="var(--healthy-fg)" /> Health Score Médio
              </div>
              <div className="kpi-value">{data.kpis.avg_health_score}/100</div>
              <div style={{ fontSize: '0.82rem', color: 'var(--healthy-fg)', marginTop: '4px' }}>
                {data.kpis.healthy_count} coletas saudáveis
              </div>
            </div>

            <div className="card">
              <div className="kpi-label" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <AlertTriangle size={15} color="var(--warning-fg)" /> Em Alerta
              </div>
              <div className="kpi-value" style={{ color: 'var(--warning-fg)' }}>
                {data.kpis.warning_count}
              </div>
              <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: '4px' }}>
                Coletas com avisos
              </div>
            </div>

            <div className="card">
              <div className="kpi-label" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <ShieldAlert size={15} color="var(--critical-fg)" /> Críticas
              </div>
              <div className="kpi-value" style={{ color: 'var(--critical-fg)' }}>
                {data.kpis.critical_count}
              </div>
              <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: '4px' }}>
                Exigem atuação prioritária
              </div>
            </div>
          </div>

          <div className="charts-grid">
            <div className="card">
              <h3 style={{ marginTop: 0, marginBottom: '14px', fontSize: '1rem' }}>
                Top Verificações com Falha / Alerta
              </h3>
              {data.topFailures.length === 0 ? (
                <p style={{ color: 'var(--muted)' }}>Nenhuma falha registrada neste período.</p>
              ) : (
                <div style={{ width: '100%', height: 260 }}>
                  <ResponsiveContainer>
                    <BarChart data={data.topFailures} layout="vertical" margin={{ left: 24, right: 16 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                      <XAxis type="number" allowDecimals={false} stroke="var(--muted)" />
                      <YAxis type="category" dataKey="check_name" width={145} stroke="var(--muted)" fontSize={12} />
                      <Tooltip />
                      <Bar dataKey="issue_count" name="Ocorrências" fill="var(--accent)" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="card">
              <h3 style={{ marginTop: 0, marginBottom: '14px', fontSize: '1rem' }}>
                Evolução do Health Score Médio
              </h3>
              {data.trend.length === 0 ? (
                <p style={{ color: 'var(--muted)' }}>Sem histórico suficiente no período.</p>
              ) : (
                <div style={{ width: '100%', height: 260 }}>
                  <ResponsiveContainer>
                    <LineChart data={data.trend} margin={{ left: 0, right: 16 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                      <XAxis dataKey="day" stroke="var(--muted)" fontSize={12} />
                      <YAxis domain={[0, 100]} stroke="var(--muted)" />
                      <Tooltip />
                      <Line
                        type="monotone"
                        dataKey="avg_score"
                        name="Score Médio"
                        stroke="var(--accent)"
                        strokeWidth={2.5}
                        dot={{ r: 3 }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0, marginBottom: '14px', fontSize: '1rem' }}>
              Estações que Precisam de Atenção
            </h3>
            {data.attentionHosts.length === 0 ? (
              <p style={{ color: 'var(--muted)', marginBottom: 0 }}>Todas as estações estão saudáveis.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Estação</th>
                      <th>Unidade</th>
                      <th>Score</th>
                      <th>Status</th>
                      <th>Última Coleta</th>
                      <th>Ação</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.attentionHosts.map((host) => (
                      <tr key={host.id}>
                        <td>
                          <strong>{host.hostname}</strong>
                        </td>
                        <td>{host.unit_code || '-'}</td>
                        <td>{host.health_score}/100</td>
                        <td>
                          <StatusBadge status={host.overall_status} />
                        </td>
                        <td>{new Date(host.collected_at).toLocaleString('pt-BR')}</td>
                        <td>
                          <Link to={`/reports/${host.id}`} style={{ color: 'var(--accent)', fontWeight: 600 }}>
                            Ver diagnóstico
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
