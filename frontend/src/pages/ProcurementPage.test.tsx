import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { procurementService } from '@/services/procurementService';

import { ProcurementPage } from './ProcurementPage';

describe('ProcurementPage', () => {
  it('renders procurement spend KPIs and purchase orders', async () => {
    vi.spyOn(procurementService, 'getProcurementReport').mockResolvedValueOnce({
      total_orders: 1,
      status_breakdown: { approved: 1 },
      total_spend: '1250.00',
      total_paid: '500.00',
      outstanding_payables: '750.00',
      orders: [],
    });
    vi.spyOn(procurementService, 'listPurchaseOrders').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'po-1',
          po_number: 'PO-2026-060',
          supplier: 'sup-1',
          supplier_code: 'SUP-01',
          supplier_name: 'MedDirect Global',
          warehouse: 'wh-1',
          warehouse_code: 'WH-CEN',
          status: 'approved',
          expected_delivery_date: '2026-12-30',
          total_amount: '1250.00',
          created_at: '2026-12-20T00:00:00Z',
        },
      ],
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <ProcurementPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('PO-2026-060')).toBeInTheDocument();
      expect(screen.getAllByText('$1250.00').length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText('$750.00')).toBeInTheDocument();
      expect(screen.getByText('Dispatch')).toBeInTheDocument();
    });
  });
});
