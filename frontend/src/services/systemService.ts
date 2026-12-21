import { apiClient } from '@/lib/apiClient';
import type { HealthStatusResponse } from '@/types/api';

export interface GlobalSearchItem {
  id: string;
  entity_type: string;
  title: string;
  subtitle: string;
  route: string;
}

export interface GlobalSearchResponse {
  query: string;
  total_results: number;
  counts_by_type: Record<string, number>;
  results: GlobalSearchItem[];
}

export async function fetchHealthStatus(): Promise<HealthStatusResponse> {
  const { data } = await apiClient.get<HealthStatusResponse>('/health/');
  return data;
}

export const systemService = {
  fetchHealthStatus,
  async globalSearch(query: string, limit = 5) {
    const { data } = await apiClient.get<{ success: boolean; data: GlobalSearchResponse }>(
      '/search/',
      { params: { q: query, limit } },
    );
    return data.data;
  },
};
