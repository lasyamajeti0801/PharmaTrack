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

export const inventoryService = {
  async listWarehouses(params?: Record<string, string | number | boolean | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<Warehouse>>('/warehouses/', { params });
    return data;
  },
};
