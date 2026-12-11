import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Upload } from 'lucide-react';
import { ImportModal } from '../components/ImportModal';
import { StatusBadge } from '../components/StatusBadge';
import { api, ApiError } from '../services/api';
import type { DiagnosticReportRow } from '../types/api';

export function ReportsPage() {
  const [items, setItems] = useState<DiagnosticReportRow[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [status, setStatus] = useState('');
  const [hostname, setHostname] = useState('');
  const [unitCode, setUnitCode] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showImport, setShowImport] = useState(false);

  const loadReports = useCallback(() => {
    setLoading(true);
    setError(null);
    api
      .listReports({
        page,
        limit: 12,
        status: status || undefined,
        hostname: hostname.trim() || undefined,
        unit_code: unitCode.trim() || undefined,
      })
      .then((res) => {
        setItems(res.items);
        setTotalPages(res.pagination.totalPages);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Erro ao listar diagnósticos.'))
      .finally(() => setLoading(false));
  }, [page, status, hostname, unitCode]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Histórico de Diagnósticos</h1>
          <p className="page-subtitle">Consulte coletas enviadas pelo agente ou importe arquivos JSON offline</p>
        </div>

        <button type="button" className="btn btn-primary" onClick={() => setShowImport(true)}>
          <Upload size={16} />
          <span>Importar JSON</span>
        </button>
      </div>

      <div className="card" style={{ marginBottom: '16px', display: 'flex', flexWrap: 'wrap', gap: '10px' }}>
        <input
          className="input"
          placeholder="Filtrar por hostname..."
          value={hostname}
          onChange={(e) => {
            setPage(1);
            setHostname(e.target.value);
          }}
        />
        <input
          className="input"
          placeholder="Unidade (ex.: RECEP-01)"
          value={unitCode}
          onChange={(e) => {
            setPage(1);
            setUnitCode(e.target.value);
          }}
        />
        <select
          className="select"
          value={status}
          onChange={(e) => {
            setPage(1);
            setStatus(e.target.value);
          }}
        >
          <option value="">Todos os status</option>
          <option value="healthy">Saudável</option>
          <option value="warning">Alerta</option>
          <option value="critical">Crítico</option>
        </select>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="card">
        {loading ? (
          <div>Carregando relatórios...</div>
        ) : items.length === 0 ? (
          <div style={{ color: 'var(--muted)' }}>Nenhum diagnóstico encontrado para os filtros informados.</div>
        ) : (
          <>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Estação</th>
                    <th>Unidade</th>
                    <th>Score</th>
                    <th>Status</th>
                    <th>Origem</th>
                    <th>Coleta</th>
                    <th>Detalhes</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((row) => (
                    <tr key={row.id}>
                      <td>
                        <strong>{row.hostname}</strong>
                        <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
                          {row.machine_id ? `${row.machine_id} · ` : ''}
                          {row.os_name} {row.os_version}
                        </div>
                      </td>
                      <td>{row.unit_code || '-'}</td>
                      <td>
                        <strong>{row.health_score}</strong>/100
                      </td>
                      <td>
                        <StatusBadge status={row.overall_status} />
                      </td>
                      <td>{row.source_type}</td>
                      <td>{new Date(row.collected_at).toLocaleString('pt-BR')}</td>
                      <td>
                        <Link to={`/reports/${row.id}`} style={{ color: 'var(--accent)', fontWeight: 600 }}>
                          Abrir
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '16px' }}>
              <span style={{ fontSize: '0.85rem', color: 'var(--muted)' }}>
                Página {page} de {totalPages}
              </span>
              <div style={{ display: 'flex', gap: '8px' }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                >
                  Anterior
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Próxima
                </button>
              </div>
            </div>
          </>
        )}
      </div>

      {showImport && (
        <ImportModal
          onClose={() => setShowImport(false)}
          onSuccess={() => {
            setShowImport(false);
            setPage(1);
            loadReports();
          }}
        />
      )}
    </div>
  );
}
