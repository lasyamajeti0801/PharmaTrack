import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { distributionService } from '@/services/distributionService';

import { OrdersPage } from './OrdersPage';

describe('OrdersPage', () => {
  it('renders distribution analytics KPIs and sales orders', async () => {
    vi.spyOn(distributionService, 'getAnalytics').mockResolvedValueOnce({
      total_orders: 1,
      total_order_value: '420.00',
      order_status_breakdown: { approved: 1 },
      total_shipments: 1,
      in_transit_shipments: 0,
      delivered_shipments: 1,
      cold_chain_shipments: 0,
      shipment_status_breakdown: { delivered: 1 },
      on_time_delivery_rate_pct: 99.5,
      returns_count: 0,
    });
    vi.spyOn(distributionService, 'listSalesOrders').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'so-1',
          order_number: 'SO-2026-070',
          customer: 'cust-1',
          customer_code: 'CUST-01',
          customer_name: 'Metro Care Pharmacy',
          warehouse: 'wh-1',
          warehouse_code: 'WH-CEN',
          status: 'approved',
          requested_delivery_date: '2026-12-30',
          total_amount: '420.00',
          created_at: '2026-12-20T00:00:00Z',
        },
      ],
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <OrdersPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('SO-2026-070')).toBeInTheDocument();
      expect(screen.getByText('Metro Care Pharmacy')).toBeInTheDocument();
      expect(screen.getByText('99.5%')).toBeInTheDocument();
      expect(screen.getByText('Reserve Stock')).toBeInTheDocument();
    });
  });
});
