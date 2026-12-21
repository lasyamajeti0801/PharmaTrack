import { apiClient } from '@/lib/apiClient';
import type { PaginatedResponse } from '@/types/api';

export interface MedicineBatch {
  id: string;
  batch_number: string;
  medicine: string;
  medicine_sku: string;
  medicine_name: string;
  warehouse: string;
  warehouse_code: string;
  location: string | null;
  location_code: string;
  manufacturing_date: string;
  expiry_date: string;
  days_until_expiry: number;
  shelf_life_days: number;
  remaining_shelf_life_pct: number;
  initial_quantity: number;
  quantity_remaining: number;
  status: 'active' | 'quarantined' | 'expired' | 'recalled' | 'depleted';
  certificate_of_analysis: string;
  quarantine_reason: string;
  created_at: string;
}

export interface ExpiringSummary {
  within_30_days: number;
  within_60_days: number;
  within_90_days: number;
  expired_count: number;
}

export interface ExpiringBatchesResponse {
  window_days: number;
  summary: ExpiringSummary;
  count: number;
  batches: MedicineBatch[];
}

export interface MedicineRecall {
  id: string;
  recall_number: string;
  medicine: string;
  medicine_sku: string;
  medicine_name: string;
  affected_batch_numbers: string[];
  severity: 'class_i' | 'class_ii' | 'class_iii';
  status: 'initiated' | 'in_progress' | 'completed' | 'cancelled';
  reason: string;
  regulatory_authority: string;
  initiated_at: string;
}

export interface DamagedStockReport {
  id: string;
  report_number: string;
  batch: string;
  batch_number: string;
  medicine_sku: string;
  medicine_name: string;
  warehouse_code: string;
  quantity_damaged: number;
  cause: string;
  disposal_status: string;
  notes: string;
  created_at: string;
}

export const batchesService = {
  async listBatches(params?: Record<string, string | number | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<MedicineBatch>>('/batches/', { params });
    return data;
  },

  async getExpiringSummary(days = 60): Promise<ExpiringBatchesResponse> {
    const { data } = await apiClient.get<{ success: boolean; data: ExpiringBatchesResponse }>(
      '/batches/expiring/',
      { params: { days } },
    );
    return data.data;
  },

  async quarantineBatch(id: string, reason = 'Quality control quarantine') {
    const { data } = await apiClient.post<{ success: boolean; data: MedicineBatch }>(
      `/batches/${id}/quarantine/`,
      { reason },
    );
    return data.data;
  },

  async quarantineExpired() {
    const { data } = await apiClient.post<{
      success: boolean;
      data: { quarantined_count: number; batch_numbers: string[] };
    }>('/batches/quarantine-expired/');
    return data.data;
  },

  async listRecalls() {
    const { data } = await apiClient.get<PaginatedResponse<MedicineRecall>>('/recalls/');
    return data;
  },

  async listDamagedStock() {
    const { data } = await apiClient.get<PaginatedResponse<DamagedStockReport>>('/damaged-stock/');
    return data;
  },
};
