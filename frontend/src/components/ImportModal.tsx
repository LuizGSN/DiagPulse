import { useState, type ChangeEvent } from 'react';
import { Upload, X } from 'lucide-react';
import { api, ApiError } from '../services/api';

interface ImportModalProps {
  onClose: () => void;
  onSuccess: () => void;
}

const MAX_FILE_BYTES = 1024 * 1024;

export function ImportModal({ onClose, onSuccess }: ImportModalProps) {
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleFileChange = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setError(null);

    if (!file.name.toLowerCase().endsWith('.json')) {
      setError('Selecione um arquivo .json gerado pelo agente DiagPulse.');
      return;
    }

    if (file.size > MAX_FILE_BYTES) {
      setError('O arquivo excede o limite de 1 MB.');
      return;
    }

    setSubmitting(true);
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      await api.importReportJson(parsed);
      onSuccess();
    } catch (err) {
      if (err instanceof SyntaxError) {
        setError('Arquivo JSON inválido.');
      } else if (err instanceof ApiError) {
        setError(
          err.status === 409
            ? `Conflito de nomenclatura (409): ${err.message}`
            : err.message
        );
      } else {
        setError('Falha ao importar o relatório.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        background: 'rgba(15, 23, 42, 0.6)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '16px',
        zIndex: 50,
      }}
    >
      <div className="card" style={{ maxWidth: '460px', width: '100%' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
          <h3 style={{ margin: 0 }}>Importar Relatório JSON (Offline)</h3>
          <button type="button" className="btn btn-secondary" onClick={onClose} aria-label="Fechar">
            <X size={16} />
          </button>
        </div>

        <p style={{ color: 'var(--muted)', fontSize: '0.9rem', marginTop: 0 }}>
          Envie o arquivo <code>diagpulse-*.json</code> gerado na estação atendida para centralizá-lo no histórico.
        </p>

        {error && <div className="error-banner">{error}</div>}

        <label
          style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: '8px',
            padding: '24px',
            border: '2px dashed var(--border)',
            borderRadius: '10px',
            cursor: submitting ? 'wait' : 'pointer',
            background: 'var(--surface-alt)',
          }}
        >
          <Upload size={24} color="var(--accent)" />
          <span style={{ fontWeight: 600, fontSize: '0.92rem' }}>
            {submitting ? 'Importando relatório...' : 'Clique para selecionar arquivo .json'}
          </span>
          <input
            type="file"
            accept=".json,application/json"
            onChange={handleFileChange}
            disabled={submitting}
            style={{ display: 'none' }}
          />
        </label>
      </div>
    </div>
  );
}
