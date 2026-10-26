import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import History from '../screens/History';
import * as client from '../api/client';
import explainFixture from './fixtures/explain_response.json';

vi.mock('../api/client', async () => {
  const actual = await vi.importActual<typeof client>('../api/client');
  return {
    ...actual,
    getHistory: vi.fn(),
    getHistoryDetail: vi.fn(),
  };
});

describe('History Screen Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders scan items and handles click to open details', async () => {
    const mockItems = [
      {
        id: 'scan_001',
        device_id: 'dev_123',
        created_at: '2026-10-26T10:00:00Z',
        headline: 'Château Lynch-Bages 2018',
        vintage: 2018,
        tier: 'identified_wine',
      },
      {
        id: 'scan_002',
        device_id: 'dev_123',
        created_at: '2026-10-25T14:30:00Z',
        headline: 'Faiveley Mercurey 2020',
        vintage: 2020,
        tier: 'identified_wine',
      },
    ];

    vi.mocked(client.getHistory).mockResolvedValueOnce(mockItems as any);
    vi.mocked(client.getHistoryDetail).mockResolvedValueOnce({
      id: 'scan_001',
      response: explainFixture as any,
    });

    render(
      <MemoryRouter>
        <History />
      </MemoryRouter>
    );

    // Initial loading indicator
    expect(screen.getByText(/Loading history/i)).toBeInTheDocument();

    // Scan items appear
    await waitFor(() => {
      expect(screen.getByText('Château Lynch-Bages 2018')).toBeInTheDocument();
      expect(screen.getByText('Faiveley Mercurey 2020')).toBeInTheDocument();
    });

    // Click on the first item
    const firstItemBtn = screen.getByRole('button', {
      name: /Open scan for Château Lynch-Bages 2018/i,
    });
    await userEvent.click(firstItemBtn);

    expect(client.getHistoryDetail).toHaveBeenCalledWith('scan_001');
  });

  it('renders empty state when history is empty', async () => {
    vi.mocked(client.getHistory).mockResolvedValueOnce([]);

    render(
      <MemoryRouter>
        <History />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/No scans yet/i)).toBeInTheDocument();
      expect(
        screen.getByRole('button', { name: /Scan a bottle/i })
      ).toBeInTheDocument();
    });
  });
});
