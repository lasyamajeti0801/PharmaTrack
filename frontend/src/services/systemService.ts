import { apiClient } from '@/lib/apiClient';
import type { HealthStatusResponse } from '@/types/api';

export async function fetchHealthStatus(): Promise<HealthStatusResponse> {
  const { data } = await apiClient.get<HealthStatusResponse>('/health/');
  return data;
}
