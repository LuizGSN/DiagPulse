import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { KeyRound, Plus, Trash2 } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { api, ApiError } from '../services/api';
import type { ApiKeyItem, Unit } from '../types/api';

export function SettingsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';

  const [units, setUnits] = useState<Unit[]>([]);
  const [keys, setKeys] = useState<ApiKeyItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [newApiKeyPlain, setNewApiKeyPlain] = useState<string | null>(null);

  const [unitCode, setUnitCode] = useState('');
  const [unitName, setUnitName] = useState('');
  const [unitDesc, setUnitDesc] = useState('');
  const [keyLabel, setKeyLabel] = useState('');

  const loadData = useCallback(() => {
    setError(null);
    api
      .listUnits()
      .then((res) => setUnits(res.items))
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Erro ao carregar unidades.'));

    if (isAdmin) {
      api
        .listApiKeys()
        .then((res) => setKeys(res.items))
        .catch((err) => setError(err instanceof ApiError ? err.message : 'Erro ao carregar chaves.'));
    }
  }, [isAdmin]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreateUnit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.createUnit({ code: unitCode, name: unitName, description: unitDesc });
      setUnitCode('');
      setUnitName('');
      setUnitDesc('');
      loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Erro ao criar unidade.');
    }
  };

  const handleCreateKey = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setNewApiKeyPlain(null);
    try {
      const res = await api.createApiKey(keyLabel);
      setNewApiKeyPlain(res.apiKey);
      setKeyLabel('');
      loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Erro ao gerar API Key.');
    }
  };

  const handleRevokeKey = async (id: string) => {
    setError(null);
    try {
      await api.revokeApiKey(id);
      loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Erro ao revogar chave.');
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Unidades & Chaves do Agente</h1>
          <p className="page-subtitle">Cadastre setores e gerencie credenciais para upload automático do CLI Python</p>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}
      {newApiKeyPlain && (
        <div className="success-banner">
          <strong>Nova API Key gerada (exibida apenas uma vez):</strong>{' '}
          <code style={{ userSelect: 'all' }}>{newApiKeyPlain}</code>
        </div>
      )}

      <div className="charts-grid">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Unidades / Setores</h3>
          {isAdmin && (
            <form onSubmit={handleCreateUnit} style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginBottom: '16px' }}>
              <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                <input
                  className="input"
                  placeholder="Código (ex.: COLET-01)"
                  value={unitCode}
                  onChange={(e) => setUnitCode(e.target.value)}
                  required
                />
                <input
                  className="input"
                  style={{ flex: 1 }}
                  placeholder="Nome do setor"
                  value={unitName}
                  onChange={(e) => setUnitName(e.target.value)}
                  required
                />
              </div>
              <div style={{ display: 'flex', gap: '8px' }}>
                <input
                  className="input"
                  style={{ flex: 1 }}
                  placeholder="Descrição opcional"
                  value={unitDesc}
                  onChange={(e) => setUnitDesc(e.target.value)}
                />
                <button type="submit" className="btn btn-primary">
                  <Plus size={16} /> Adicionar
                </button>
              </div>
            </form>
          )}

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Código</th>
                  <th>Nome</th>
                  <th>Descrição</th>
                </tr>
              </thead>
              <tbody>
                {units.map((u) => (
                  <tr key={u.id}>
                    <td>
                      <strong>{u.code}</strong>
                    </td>
                    <td>{u.name}</td>
                    <td style={{ color: 'var(--muted)' }}>{u.description || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0, display: 'flex', alignItems: 'center', gap: '8px' }}>
            <KeyRound size={18} /> API Keys para Agentes
          </h3>
          {!isAdmin ? (
            <p style={{ color: 'var(--muted)' }}>Apenas administradores podem gerenciar API Keys.</p>
          ) : (
            <>
              <form onSubmit={handleCreateKey} style={{ display: 'flex', gap: '8px', marginBottom: '16px' }}>
                <input
                  className="input"
                  style={{ flex: 1 }}
                  placeholder="Rótulo da chave (ex.: Pendrive Suporte N1)"
                  value={keyLabel}
                  onChange={(e) => setKeyLabel(e.target.value)}
                  required
                />
                <button type="submit" className="btn btn-primary">
                  <Plus size={16} /> Gerar Chave
                </button>
              </form>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Rótulo</th>
                      <th>Prefixo</th>
                      <th>Status</th>
                      <th>Ação</th>
                    </tr>
                  </thead>
                  <tbody>
                    {keys.map((k) => (
                      <tr key={k.id}>
                        <td>{k.label}</td>
                        <td>
                          <code>{k.key_prefix}...</code>
                        </td>
                        <td>{k.active ? 'Ativa' : 'Revogada'}</td>
                        <td>
                          {k.active && (
                            <button
                              type="button"
                              className="btn btn-danger"
                              onClick={() => handleRevokeKey(k.id)}
                            >
                              <Trash2 size={14} /> Revogar
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
