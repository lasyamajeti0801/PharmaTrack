import { apiClient } from '@/lib/apiClient';
import type { PaginatedResponse } from '@/types/api';

export interface Invoice {
  id: string;
  invoice_number: string;
  order_number: string;
  customer: string;
  customer_code: string;
  customer_name: string;
  tax_rule_code: string;
  discount_rule_code: string;
  issue_date: string;
  due_date: string;
  status: string;
  subtotal_amount: string;
  discount_amount: string;
  tax_amount: string;
  total_amount: string;
  amount_paid: string;
  balance_due: string;
  currency: string;
}

export interface ReceivablesSummary {
  total_receivable: string;
  overdue_receivable: string;
  open_invoice_count: number;
  aging_buckets: {
    current: string;
    '1_30_days': string;
    '31_60_days': string;
    '61_plus_days': string;
  };
  customers: {
    customer_id: string;
    customer_code: string;
    customer_name: string;
    open_invoices: number;
    balance_due: string;
  }[];
}

export interface SupplierPayablesSummary {
  total_payable: string;
  overdue_payable: string;
  open_po_count: number;
  payables: {
    purchase_order_id: string;
    po_number: string;
    supplier_code: string;
    supplier_name: string;
    po_status: string;
    total_amount: string;
    paid_amount: string;
    balance_due: string;
    due_date: string;
    is_overdue: boolean;
  }[];
}

export interface RevenueAnalytics {
  invoice_count: number;
  gross_billed: string;
  collected_revenue: string;
  outstanding_receivables: string;
  total_discounts: string;
  total_tax: string;
  procurement_spend: string;
  net_operating_cashflow: string;
  collection_rate_pct: number;
  monthly_trend: {
    month: string;
    billed: string;
    collected: string;
  }[];
  top_medicines: {
    sku: string;
    brand_name: string;
    units_billed: number;
    revenue: string;
  }[];
}

export const billingService = {
  async listInvoices(params?: Record<string, string | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<Invoice>>('/invoices/', { params });
    return data;
  },

  async voidInvoice(id: string) {
    const { data } = await apiClient.post<{ success: boolean; data: Invoice }>(
      `/invoices/${id}/void/`,
      { reason: 'Voided from billing register' },
    );
    return data.data;
  },

  async flagOverdueInvoices() {
    const { data } = await apiClient.post<{
      success: boolean;
      data: { flagged_count: number; invoice_numbers: string[] };
    }>('/invoices/flag-overdue/');
    return data.data;
  },

  async getReceivables(): Promise<ReceivablesSummary> {
    const { data } = await apiClient.get<{ success: boolean; data: ReceivablesSummary }>(
      '/invoices/receivables/',
    );
    return data.data;
  },

  async getPayables(): Promise<SupplierPayablesSummary> {
    const { data } = await apiClient.get<{ success: boolean; data: SupplierPayablesSummary }>(
      '/payables/',
    );
    return data.data;
  },

  async getRevenueAnalytics(): Promise<RevenueAnalytics> {
    const { data } = await apiClient.get<{ success: boolean; data: RevenueAnalytics }>(
      '/invoices/revenue-analytics/',
    );
    return data.data;
  },
};
