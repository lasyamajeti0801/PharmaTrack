import type { UserRole } from '@/config/navigation';
import { apiClient } from '@/lib/apiClient';

export interface AuthUser {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  role: UserRole;
  phone: string;
  department: string;
  is_verified: boolean;
  is_active: boolean;
}

export interface LoginResponse {
  access: string;
  refresh: string;
  user: AuthUser;
}

export interface RegisterPayload {
  email: string;
  password: string;
  password_confirm: string;
  first_name: string;
  last_name: string;
  role: Exclude<UserRole, 'super_admin'>;
  phone?: string;
  department?: string;
}

export const authService = {
  async login(email: string, password: string): Promise<LoginResponse> {
    const { data } = await apiClient.post<LoginResponse>('/auth/login/', { email, password });
    return data;
  },

  async register(payload: RegisterPayload): Promise<{ user: AuthUser; message: string }> {
    const { data } = await apiClient.post<{
      success: boolean;
      message: string;
      data: { user: AuthUser };
    }>('/auth/register/', payload);
    return { user: data.data.user, message: data.message };
  },

  async logout(refreshToken: string): Promise<void> {
    await apiClient.post('/auth/logout/', { refresh: refreshToken });
  },

  async requestPasswordReset(email: string): Promise<string> {
    const { data } = await apiClient.post<{ success: boolean; message: string }>(
      '/auth/password-reset/',
      { email },
    );
    return data.message;
  },

  async confirmPasswordReset(payload: {
    uid: string;
    token: string;
    new_password: string;
    new_password_confirm: string;
  }): Promise<string> {
    const { data } = await apiClient.post<{ success: boolean; message: string }>(
      '/auth/password-reset/confirm/',
      payload,
    );
    return data.message;
  },

  async getProfile(): Promise<AuthUser> {
    const { data } = await apiClient.get<{ success: boolean; data: { user: AuthUser } }>(
      '/auth/me/',
    );
    return data.data.user;
  },

  async updateProfile(payload: {
    first_name: string;
    last_name: string;
    phone: string;
    department: string;
  }): Promise<{ user: AuthUser; message: string }> {
    const { data } = await apiClient.patch<{
      success: boolean;
      message: string;
      data: { user: AuthUser };
    }>('/auth/me/', payload);
    return { user: data.data.user, message: data.message };
  },

  async changePassword(payload: {
    current_password: string;
    new_password: string;
    new_password_confirm: string;
  }): Promise<string> {
    const { data } = await apiClient.post<{ success: boolean; message: string }>(
      '/auth/change-password/',
      payload,
    );
    return data.message;
  },
};
