import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import App from '../App';
import { ImportModal } from '../components/ImportModal';
import { StatusBadge } from '../components/StatusBadge';
import { ApiError, api } from '../services/api';

describe('JaReiniciou Frontend', () => {
  it('renders login page when unauthenticated', () => {
    localStorage.clear();
    render(<App />);
    expect(screen.getByText('JáReiniciou?')).toBeInTheDocument();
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

  it('displays 409 conflict banner when ImportModal encounters duplicate nomenclature', async () => {
    const onClose = vi.fn();
    const onSuccess = vi.fn();
    const spy = vi
      .spyOn(api, 'importReportJson')
      .mockRejectedValueOnce(new ApiError(409, "o codigo 'LAB-01' ja pertence a outro PC", 'UNIT_CODE_CONFLICT'));

    const { container } = render(<ImportModal onClose={onClose} onSuccess={onSuccess} />);
    const input = container.querySelector('input[type="file"]') as HTMLInputElement;
    const jsonFile = new File([JSON.stringify({ schema_version: '1.0.0' })], 'report.json', {
      type: 'application/json',
    });
    Object.defineProperty(jsonFile, 'text', {
      value: async () => JSON.stringify({ schema_version: '1.0.0' }),
    });

    fireEvent.change(input, { target: { files: [jsonFile] } });

    await waitFor(() => {
      expect(screen.getByText(/Conflito de nomenclatura \(409\):/i)).toBeInTheDocument();
    });
    expect(onSuccess).not.toHaveBeenCalled();
    spy.mockRestore();
  });
});
