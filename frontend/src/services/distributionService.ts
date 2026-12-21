import { apiClient } from '@/lib/apiClient';
import type { PaginatedResponse } from '@/types/api';

export interface SalesOrder {
  id: string;
  order_number: string;
  customer: string;
  customer_code: string;
  customer_name: string;
  warehouse: string;
  warehouse_code: string;
  status: string;
  requested_delivery_date: string | null;
  total_amount: string;
  created_at: string;
}

export interface Shipment {
  id: string;
  shipment_number: string;
  sales_order: string;
  order_number: string;
  customer_name: string;
  warehouse_code: string;
  distributor_code: string;
  carrier_name: string;
  tracking_number: string;
  status: string;
  cold_chain_container: boolean;
  estimated_arrival: string | null;
  delivered_at: string | null;
}

export interface Distributor {
  id: string;
  code: string;
  name: string;
  license_number: string;
  coverage_region: string;
  supports_cold_chain: boolean;
  fleet_size: number;
  is_active: boolean;
}

export interface DistributionAnalytics {
  total_orders: number;
  total_order_value: string;
  order_status_breakdown: Record<string, number>;
  total_shipments: number;
  in_transit_shipments: number;
  delivered_shipments: number;
  cold_chain_shipments: number;
  shipment_status_breakdown: Record<string, number>;
  on_time_delivery_rate_pct: number;
  returns_count: number;
}

export const distributionService = {
  async getAnalytics(): Promise<DistributionAnalytics> {
    const { data } = await apiClient.get<{ success: boolean; data: DistributionAnalytics }>(
      '/sales-orders/analytics/',
    );
    return data.data;
  },

  async listSalesOrders(params?: Record<string, string | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<SalesOrder>>('/sales-orders/', {
      params,
    });
    return data;
  },

  async approveOrder(id: string) {
    const { data } = await apiClient.post<{ success: boolean; data: SalesOrder }>(
      `/sales-orders/${id}/approve/`,
    );
    return data.data;
  },

  async reserveOrder(id: string) {
    const { data } = await apiClient.post<{ success: boolean; data: SalesOrder }>(
      `/sales-orders/${id}/reserve/`,
    );
    return data.data;
  },

  async cancelOrder(id: string) {
    const { data } = await apiClient.post<{ success: boolean; data: SalesOrder }>(
      `/sales-orders/${id}/cancel/`,
    );
    return data.data;
  },

  async listShipments(params?: Record<string, string | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<Shipment>>('/shipments/', { params });
    return data;
  },

  async capturePOD(id: string, recipientName: string) {
    const { data } = await apiClient.post(`/shipments/${id}/proof-of-delivery/`, {
      recipient_name: recipientName,
    });
    return data;
  },

  async listDistributors() {
    const { data } = await apiClient.get<PaginatedResponse<Distributor>>('/distributors/');
    return data;
  },
};
