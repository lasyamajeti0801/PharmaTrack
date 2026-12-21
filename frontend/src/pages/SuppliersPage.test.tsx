import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { suppliersService } from '@/services/suppliersService';

import { SuppliersPage } from './SuppliersPage';

describe('SuppliersPage', () => {
  it('renders supplier directory metrics and compliance badges', async () => {
    vi.spyOn(suppliersService, 'listSuppliers').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'sup-1',
          code: 'SUP-MED-01',
          name: 'Apex BioSupply',
          license_number: 'LIC-FDA-901',
          tax_id: '',
          contact_person: 'Alex Reed',
          email: 'orders@apexbiosupply.test',
          phone: '',
          city: 'Boston',
          country: 'USA',
          payment_terms_days: 30,
          lead_time_days: 5,
          reliability_score: '98.50',
          is_approved: true,
          is_active: true,
          offering_count: 12,
        },
      ],
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <SuppliersPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('Apex BioSupply')).toBeInTheDocument();
      expect(screen.getByText('LIC-FDA-901')).toBeInTheDocument();
      expect(screen.getByText('Approved')).toBeInTheDocument();
      expect(screen.getByText('Suspend')).toBeInTheDocument();
    });
  });
});
