import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import App from '../App';
import { ImportModal } from '../components/ImportModal';
import { StatusBadge } from '../components/StatusBadge';

describe('DiagPulse Frontend', () => {
  it('renders login page when unauthenticated', () => {
    localStorage.clear();
    render(<App />);
    expect(screen.getByText('DiagPulse')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /entrar/i })).toBeInTheDocument();
  });

  it('renders localized status badges', () => {
    render(
      <div>
        <StatusBadge status="healthy" />
        <StatusBadge status="warning" />
        <StatusBadge status="critical" />
      </div>
    );
    expect(screen.getByText('Saudável')).toBeInTheDocument();
    expect(screen.getByText('Alerta')).toBeInTheDocument();
    expect(screen.getByText('Crítico')).toBeInTheDocument();
  });

  it('rejects non-json files in ImportModal', () => {
    const onClose = vi.fn();
    const onSuccess = vi.fn();
    const { container } = render(<ImportModal onClose={onClose} onSuccess={onSuccess} />);
    const input = container.querySelector('input[type="file"]') as HTMLInputElement;
    const badFile = new File(['hello'], 'notes.txt', { type: 'text/plain' });

    fireEvent.change(input, { target: { files: [badFile] } });
    expect(screen.getByText(/selecione um arquivo \.json/i)).toBeInTheDocument();
    expect(onSuccess).not.toHaveBeenCalled();
  });
});
