import { apiClient } from '@/lib/apiClient';
import type { PaginatedResponse } from '@/types/api';

export interface PurchaseOrder {
  id: string;
  po_number: string;
  supplier: string;
  supplier_code: string;
  supplier_name: string;
  warehouse: string;
  warehouse_code: string;
  status: string;
  expected_delivery_date: string | null;
  total_amount: string;
  created_at: string;
}

export interface PurchaseRequisition {
  id: string;
  requisition_number: string;
  warehouse_code: string;
  status: string;
  needed_by: string | null;
  total_estimated_cost: string;
  justification: string;
}

export interface ProcurementReport {
  total_orders: number;
  status_breakdown: Record<string, number>;
  total_spend: string;
  total_paid: string;
  outstanding_payables: string;
  orders: {
    po_number: string;
    supplier_code: string;
    supplier_name: string;
    warehouse_code: string;
    status: string;
    total_amount: string;
    paid_amount: string;
    balance_due: string;
    created_at: string;
  }[];
}

export const procurementService = {
  async listPurchaseOrders(params?: Record<string, string | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<PurchaseOrder>>('/purchase-orders/', {
      params,
    });
    return data;
  },

  async listRequisitions(params?: Record<string, string | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<PurchaseRequisition>>(
      '/purchase-requisitions/',
      { params },
    );
    return data;
  },

  async getProcurementReport(): Promise<ProcurementReport> {
    const { data } = await apiClient.get<{ success: boolean; data: ProcurementReport }>(
      '/purchase-orders/report/',
    );
    return data.data;
  },

  async approvePurchaseOrder(id: string) {
    const { data } = await apiClient.post<{ success: boolean; data: PurchaseOrder }>(
      `/purchase-orders/${id}/approve/`,
    );
    return data.data;
  },

  async dispatchPurchaseOrder(id: string) {
    const { data } = await apiClient.post<{ success: boolean; data: PurchaseOrder }>(
      `/purchase-orders/${id}/dispatch/`,
    );
    return data.data;
  },
};
