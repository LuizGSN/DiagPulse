import { useState, type FormEvent } from 'react';
import { Activity } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { ApiError } from '../services/api';

const DEMO_MODE = import.meta.env.VITE_DEMO_MODE === 'true';

export function LoginPage() {
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Não foi possível conectar ao servidor.');
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = () => {
    setEmail('admin@jareiniciou.local');
    setPassword('JaReiniciou!Demo2026');
  };

  return (
    <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: '16px' }}>
      <div className="card" style={{ maxWidth: '420px', width: '100%', padding: '28px' }}>
        <div className="brand" style={{ marginBottom: '8px' }}>
          <Activity size={26} />
          <span>JáReiniciou?</span>
        </div>
        <p style={{ color: 'var(--muted)', fontSize: '0.9rem', marginTop: 0, marginBottom: '20px' }}>
          Painel de Diagnóstico de Estações & Suporte Técnico
        </p>

        {error && <div className="error-banner">{error}</div>}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <label style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontSize: '0.88rem', fontWeight: 600 }}>
            E-mail
            <input
              className="input"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="tecnico@empresa.local"
              required
            />
          </label>

          <label style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontSize: '0.88rem', fontWeight: 600 }}>
            Senha
            <input
              className="input"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              required
            />
          </label>

          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? 'Entrando...' : 'Entrar'}
          </button>

          {DEMO_MODE && (
            <button type="button" className="btn btn-secondary" onClick={fillDemo}>
              Preencher credenciais Demo
            </button>
          )}
        </form>
      </div>
    </div>
  );
}
