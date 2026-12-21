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
};
