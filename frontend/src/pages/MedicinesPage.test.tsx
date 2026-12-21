import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { productsService } from '@/services/productsService';

import { MedicinesPage } from './MedicinesPage';

describe('MedicinesPage', () => {
  it('renders fetched medicine SKUs with cold-chain badges', async () => {
    vi.spyOn(productsService, 'listMedicines').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'med-1',
          sku: 'SKU-INS-100',
          ndc_code: '',
          barcode: null,
          generic_name: 'Insulin Glargine',
          brand_name: 'GlargineCare',
          category: 'cat-1',
          category_name: 'Biologics',
          manufacturer: 'mfg-1',
          manufacturer_name: 'Apex Pharma',
          dosage_form: 'dos-1',
          dosage_form_name: 'Injectable',
          strength: '100 IU/mL',
          pack_size: 5,
          unit_price: '24.50',
          reorder_level: 30,
          storage_condition: 'refrigerated',
          cold_chain_required: true,
          min_storage_temp_c: '2.00',
          max_storage_temp_c: '8.00',
          requires_controlled_handling: false,
          is_active: true,
          description: '',
        },
      ],
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MedicinesPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('GlargineCare')).toBeInTheDocument();
      expect(screen.getByText('SKU-INS-100')).toBeInTheDocument();
      expect(screen.getByText('Cold Chain')).toBeInTheDocument();
    });
  });
});
