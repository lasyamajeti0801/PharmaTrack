import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { batchesService } from '@/services/batchesService';

import { BatchesPage } from './BatchesPage';

describe('BatchesPage', () => {
  it('renders expiry summary metrics and batch traceability rows', async () => {
    vi.spyOn(batchesService, 'getExpiringSummary').mockResolvedValueOnce({
      window_days: 60,
      summary: {
        within_30_days: 2,
        within_60_days: 5,
        within_90_days: 8,
        expired_count: 1,
      },
      count: 1,
      batches: [],
    });
    vi.spyOn(batchesService, 'listBatches').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'bat-1',
          batch_number: 'BAT-2026-001',
          medicine: 'med-1',
          medicine_sku: 'SKU-AMX-500',
          medicine_name: 'AmoxilCare',
          warehouse: 'wh-1',
          warehouse_code: 'WH-CEN',
          location: null,
          location_code: '',
          manufacturing_date: '2026-01-01',
          expiry_date: '2027-01-01',
          days_until_expiry: 180,
          shelf_life_days: 365,
          remaining_shelf_life_pct: 49.3,
          initial_quantity: 200,
          quantity_remaining: 150,
          status: 'active',
          certificate_of_analysis: 'COA-1',
          quarantine_reason: '',
          created_at: '2026-01-02T00:00:00Z',
        },
      ],
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <BatchesPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('BAT-2026-001')).toBeInTheDocument();
      expect(screen.getByText('AmoxilCare')).toBeInTheDocument();
      expect(screen.getByText('150 / 200')).toBeInTheDocument();
      expect(screen.getByText('Quarantine')).toBeInTheDocument();
    });
  });
});
