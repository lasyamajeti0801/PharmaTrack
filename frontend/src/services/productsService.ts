import { apiClient } from '@/lib/apiClient';
import type { PaginatedResponse } from '@/types/api';

export interface MedicineCategory {
  id: string;
  name: string;
  code: string;
  description: string;
  is_active: boolean;
  medicine_count: number;
}

export interface Medicine {
  id: string;
  sku: string;
  ndc_code: string;
  barcode: string | null;
  generic_name: string;
  brand_name: string;
  category: string;
  category_name: string;
  manufacturer: string;
  manufacturer_name: string;
  dosage_form: string;
  dosage_form_name: string;
  strength: string;
  pack_size: number;
  unit_price: string;
  reorder_level: number;
  storage_condition: 'ambient' | 'cool' | 'refrigerated' | 'frozen';
  cold_chain_required: boolean;
  min_storage_temp_c: string;
  max_storage_temp_c: string;
  requires_controlled_handling: boolean;
  is_active: boolean;
  description: string;
}

export interface Manufacturer {
  id: string;
  name: string;
  code: string;
  country: string;
  gmp_certificate_number: string;
  contact_email: string;
  phone: string;
  is_active: boolean;
  medicine_count: number;
}

export interface DosageForm {
  id: string;
  name: string;
  code: string;
  route_of_administration: string;
  unit_of_measure: string;
  description: string;
  medicine_count: number;
}

export const productsService = {
  async listMedicines(params?: Record<string, string | number | boolean | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<Medicine>>('/medicines/', { params });
    return data;
  },

  async createMedicine(payload: Partial<Medicine>): Promise<Medicine> {
    const { data } = await apiClient.post<Medicine>('/medicines/', payload);
    return data;
  },

  async deactivateMedicine(id: string): Promise<Medicine> {
    const { data } = await apiClient.post<{ success: boolean; data: Medicine }>(
      `/medicines/${id}/deactivate/`,
    );
    return data.data;
  },

  async listCategories(params?: Record<string, string | number | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<MedicineCategory>>('/categories/', {
      params,
    });
    return data;
  },

  async listManufacturers(params?: Record<string, string | number | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<Manufacturer>>('/manufacturers/', {
      params,
    });
    return data;
  },

  async listDosageForms(params?: Record<string, string | number | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<DosageForm>>('/dosage-forms/', {
      params,
    });
    return data;
  },

  async scanMedicine(code: string): Promise<Medicine> {
    const { data } = await apiClient.get<{ success: boolean; data: Medicine }>('/medicines/scan/', {
      params: { code },
    });
    return data.data;
  },
};
