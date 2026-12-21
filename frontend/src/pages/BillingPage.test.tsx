import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { billingService } from '@/services/billingService';

import { BillingPage } from './BillingPage';
import { ReportsPage } from './ReportsPage';

describe('Financial Reporting & Billing Pages', () => {
  it('renders customer invoices and receivables KPIs on BillingPage', async () => {
    vi.spyOn(billingService, 'getReceivables').mockResolvedValueOnce({
      total_receivable: '640.00',
      overdue_receivable: '140.00',
      open_invoice_count: 1,
      aging_buckets: {
        current: '500.00',
        '1_30_days': '140.00',
        '31_60_days': '0.00',
        '61_plus_days': '0.00',
      },
      customers: [],
    });
    vi.spyOn(billingService, 'listInvoices').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'inv-1',
          invoice_number: 'INV-2026-080',
          order_number: 'SO-2026-080',
          customer: 'cust-1',
          customer_code: 'CUST-01',
          customer_name: 'Beacon Care Pharmacy',
          tax_rule_code: 'TAX-MA',
          discount_rule_code: '',
          issue_date: '2026-12-01',
          due_date: '2026-12-31',
          status: 'issued',
          subtotal_amount: '600.00',
          discount_amount: '0.00',
          tax_amount: '40.00',
          total_amount: '640.00',
          amount_paid: '0.00',
          balance_due: '640.00',
          currency: 'USD',
        },
      ],
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <BillingPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('INV-2026-080')).toBeInTheDocument();
      expect(screen.getByText('Beacon Care Pharmacy')).toBeInTheDocument();
      expect(screen.getAllByText('$640.00').length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText('PDF')).toBeInTheDocument();
    });
  });

  it('renders revenue analytics, AR aging, and payables on ReportsPage', async () => {
    vi.spyOn(billingService, 'getRevenueAnalytics').mockResolvedValueOnce({
      invoice_count: 2,
      gross_billed: '2000.00',
      collected_revenue: '1500.00',
      outstanding_receivables: '500.00',
      total_discounts: '50.00',
      total_tax: '120.00',
      procurement_spend: '900.00',
      net_operating_cashflow: '600.00',
      collection_rate_pct: 75.0,
      monthly_trend: [{ month: '2026-12', billed: '2000.00', collected: '1500.00' }],
      top_medicines: [],
    });
    vi.spyOn(billingService, 'getReceivables').mockResolvedValueOnce({
      total_receivable: '500.00',
      overdue_receivable: '100.00',
      open_invoice_count: 1,
      aging_buckets: {
        current: '400.00',
        '1_30_days': '100.00',
        '31_60_days': '0.00',
        '61_plus_days': '0.00',
      },
      customers: [],
    });
    vi.spyOn(billingService, 'getPayables').mockResolvedValueOnce({
      total_payable: '350.00',
      overdue_payable: '0.00',
      open_po_count: 1,
      payables: [
        {
          purchase_order_id: 'po-1',
          po_number: 'PO-080-01',
          supplier_code: 'SUP-01',
          supplier_name: 'MedDirect Global',
          po_status: 'approved',
          total_amount: '350.00',
          paid_amount: '0.00',
          balance_due: '350.00',
          due_date: '2027-01-15',
          is_overdue: false,
        },
      ],
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <ReportsPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('$2000.00')).toBeInTheDocument();
      expect(screen.getByText('75%')).toBeInTheDocument();
      expect(screen.getByText('PO-080-01 · MedDirect Global')).toBeInTheDocument();
    });
  });
});
