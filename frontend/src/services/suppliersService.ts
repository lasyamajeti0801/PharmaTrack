import { apiClient } from '@/lib/apiClient';
import type { PaginatedResponse } from '@/types/api';

export interface Supplier {
  id: string;
  code: string;
  name: string;
  license_number: string;
  tax_id: string;
  contact_person: string;
  email: string;
  phone: string;
  city: string;
  country: string;
  payment_terms_days: number;
  lead_time_days: number;
  reliability_score: string;
  is_approved: boolean;
  is_active: boolean;
  offering_count: number;
}

export interface CreateSupplierPayload {
  code: string;
  name: string;
  license_number: string;
  email: string;
  contact_person?: string;
  city?: string;
  country?: string;
  payment_terms_days?: number;
  lead_time_days?: number;
}

export const suppliersService = {
  async listSuppliers(params?: Record<string, string | boolean | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<Supplier>>('/suppliers/', { params });
    return data;
  },

  async createSupplier(payload: CreateSupplierPayload) {
    const { data } = await apiClient.post<Supplier>('/suppliers/', payload);
    return data;
  },

  async approveSupplier(id: string) {
    const { data } = await apiClient.post<{ success: boolean; data: Supplier }>(
      `/suppliers/${id}/approve/`,
    );
    return data.data;
  },

  async suspendSupplier(id: string) {
    const { data } = await apiClient.post<{ success: boolean; data: Supplier }>(
      `/suppliers/${id}/suspend/`,
    );
    return data.data;
  },
};
