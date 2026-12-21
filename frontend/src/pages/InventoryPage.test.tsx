import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { inventoryService } from '@/services/inventoryService';

import { InventoryPage } from './InventoryPage';

describe('InventoryPage', () => {
  it('renders inventory summary metrics and stock health badges', async () => {
    vi.spyOn(inventoryService, 'getInventorySummary').mockResolvedValueOnce({
      total_records: 1,
      total_on_hand: 150,
      total_reserved: 20,
      total_available: 130,
      low_stock_count: 0,
      active_warehouses: 2,
    });
    vi.spyOn(inventoryService, 'listInventory').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'inv-1',
          medicine: 'med-1',
          medicine_sku: 'SKU-AMX-500',
          medicine_name: 'AmoxilCare',
          warehouse: 'wh-1',
          warehouse_code: 'WH-CEN',
          location: null,
          location_code: 'A1',
          quantity_on_hand: 150,
          reserved_quantity: 20,
          available_quantity: 130,
          reorder_threshold: 50,
          updated_at: '2026-12-21T00:00:00Z',
        },
      ],
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <InventoryPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('AmoxilCare')).toBeInTheDocument();
      expect(screen.getByText('Optimal')).toBeInTheDocument();
    });
  });
});
