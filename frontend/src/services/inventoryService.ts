import { apiClient } from '@/lib/apiClient';
import type { PaginatedResponse } from '@/types/api';

export interface Warehouse {
  id: string;
  code: string;
  name: string;
  address: string;
  city: string;
  state: string;
  country: string;
  manager_name: string;
  supports_cold_chain: boolean;
  capacity_units: number;
  is_active: boolean;
  location_count: number;
}

export interface WarehouseLocation {
  id: string;
  warehouse: string;
  warehouse_code: string;
  warehouse_name: string;
  code: string;
  zone_name: string;
  storage_condition: 'ambient' | 'cool' | 'refrigerated' | 'frozen';
  max_capacity: number;
  is_quarantine_zone: boolean;
  is_active: boolean;
}

export interface InventoryItem {
  id: string;
  medicine: string;
  medicine_sku: string;
  medicine_name: string;
  warehouse: string;
  warehouse_code: string;
  location: string | null;
  location_code: string;
  quantity_on_hand: number;
  reserved_quantity: number;
  available_quantity: number;
  reorder_threshold: number;
  updated_at: string;
}

export interface InventorySummary {
  total_records: number;
  total_on_hand: number;
  total_reserved: number;
  total_available: number;
  low_stock_count: number;
  active_warehouses: number;
}

export interface StockTransaction {
  id: string;
  medicine_sku: string;
  warehouse_code: string;
  transaction_type: string;
  quantity_delta: number;
  balance_after: number;
  reference_number: string;
  reason: string;
  created_at: string;
}

export const inventoryService = {
  async listWarehouses(params?: Record<string, string | number | boolean | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<Warehouse>>('/warehouses/', { params });
    return data;
  },

  async listWarehouseLocations(params?: Record<string, string | number | boolean | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<WarehouseLocation>>(
      '/warehouse-locations/',
      { params },
    );
    return data;
  },

  async listInventory(params?: Record<string, string | number | boolean | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<InventoryItem>>('/inventory/', {
      params,
    });
    return data;
  },

  async getInventorySummary(): Promise<InventorySummary> {
    const { data } = await apiClient.get<{ success: boolean; data: InventorySummary }>(
      '/inventory/summary/',
    );
    return data.data;
  },

  async listTransactions(params?: Record<string, string | number | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<StockTransaction>>(
      '/inventory-transactions/',
      { params },
    );
    return data;
  },
};
