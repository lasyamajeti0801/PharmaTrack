import type { UserRole } from '@/config/navigation';
import { apiClient } from '@/lib/apiClient';
import type { AuthUser } from '@/services/authService';
import type { PaginatedResponse } from '@/types/api';

export interface AdminUserCreatePayload {
  email: string;
  password: string;
  first_name: string;
  last_name: string;
  role: UserRole;
  department?: string;
  is_active?: boolean;
  is_verified?: boolean;
}

export const usersService = {
  async listUsers(params?: {
    search?: string;
    role?: string;
    page?: number;
  }): Promise<PaginatedResponse<AuthUser>> {
    const { data } = await apiClient.get<PaginatedResponse<AuthUser>>('/users/', { params });
    return data;
  },

  async createUser(payload: AdminUserCreatePayload): Promise<AuthUser> {
    const { data } = await apiClient.post<AuthUser>('/users/', payload);
    return data;
  },

  async toggleActive(userId: string): Promise<AuthUser> {
    const { data } = await apiClient.post<{ success: boolean; data: AuthUser }>(
      `/users/${userId}/toggle_active/`,
    );
    return data.data;
  },
};
