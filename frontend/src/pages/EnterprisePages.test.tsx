import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AuthProvider } from '@/contexts/AuthContext';
import { apiClient, tokenStorage } from '@/lib/apiClient';
import { authService } from '@/services/authService';
import { distributionService } from '@/services/distributionService';
import { inventoryService } from '@/services/inventoryService';
import { usersService } from '@/services/usersService';

import { AdminUsersPage } from './AdminUsersPage';
import { AuditLogsPage } from './AuditLogsPage';
import { ProfilePage } from './ProfilePage';
import { ShipmentsPage } from './ShipmentsPage';
import { WarehousesPage } from './WarehousesPage';

afterEach(() => {
  vi.restoreAllMocks();
  tokenStorage.clear();
  localStorage.clear();
});

function setAuthRole(role: string, extra?: Record<string, unknown>) {
  localStorage.setItem(
    'pharmatrack_auth_user',
    JSON.stringify({
      id: 'u-test',
      email: 'user@pharmatrack.test',
      first_name: 'Alex',
      last_name: 'Morgan',
      full_name: 'Alex Morgan',
      role,
      phone: '555-0100',
      department: 'Operations',
      ...extra,
    }),
  );
  tokenStorage.setTokens('access-tok', 'refresh-tok');
}

describe('Remaining Enterprise Frontend Pages', () => {
  it('renders WarehousesPage cards and cold-chain capability badge', async () => {
    vi.spyOn(inventoryService, 'listWarehouses').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'wh-1',
          code: 'WH-CRY-01',
          name: 'Boston Cold Hub',
          address: '10 Harbor Way',
          city: 'Boston',
          state: 'MA',
          country: 'USA',
          manager_name: 'Jordan Lee',
          supports_cold_chain: true,
          capacity_units: 12000,
          is_active: true,
          location_count: 8,
        },
      ],
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <WarehousesPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('Boston Cold Hub')).toBeInTheDocument();
      expect(screen.getByText('WH-CRY-01')).toBeInTheDocument();
      expect(screen.getByText('Cold Chain')).toBeInTheDocument();
    });
  });

  it('renders ShipmentsPage shipments and switches to Distributors tab', async () => {
    vi.spyOn(distributionService, 'listShipments').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'shp-1',
          shipment_number: 'SHP-095-01',
          sales_order: 'so-1',
          order_number: 'SO-095-01',
          customer_name: 'Harbor Pharmacy',
          warehouse_code: 'WH-01',
          distributor_code: 'CAR-01',
          carrier_name: 'MedCourier',
          tracking_number: 'TRK-999',
          status: 'in_transit',
          cold_chain_container: true,
          estimated_arrival: null,
          delivered_at: null,
        },
      ],
    });
    vi.spyOn(distributionService, 'listDistributors').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'dist-1',
          code: 'CAR-01',
          name: 'MedCourier Cold Fleet',
          license_number: 'LIC-CAR-01',
          coverage_region: 'Northeast',
          supports_cold_chain: true,
          fleet_size: 14,
          is_active: true,
        },
      ],
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <ShipmentsPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('SHP-095-01')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Distributors' }));
    await waitFor(() => {
      expect(screen.getByText(/MedCourier Cold Fleet/)).toBeInTheDocument();
    });
  });

  it('renders AdminUsersPage user rows for super_admin', async () => {
    setAuthRole('super_admin');
    vi.spyOn(usersService, 'listUsers').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'usr-1',
          email: 'qc@pharmatrack.test',
          first_name: 'Taylor',
          last_name: 'QC',
          full_name: 'Taylor QC',
          role: 'qc_officer',
          is_active: true,
          is_verified: true,
          phone: '',
          department: 'Quality',
        },
      ],
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <AuthProvider>
        <QueryClientProvider client={qc}>
          <AdminUsersPage />
        </QueryClientProvider>
      </AuthProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('Taylor QC')).toBeInTheDocument();
      expect(screen.getByText('qc@pharmatrack.test')).toBeInTheDocument();
    });
  });

  it('renders AuditLogsPage records for auditor role', async () => {
    setAuthRole('auditor');
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({
      data: {
        count: 1,
        total_pages: 1,
        current_page: 1,
        page_size: 20,
        next: null,
        previous: null,
        results: [
          {
            id: 'log-1',
            actor_email: 'admin@pharmatrack.test',
            event_type: 'login_success',
            success: true,
            ip_address: '127.0.0.1',
            created_at: '2026-12-21T10:00:00Z',
          },
        ],
      },
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <AuthProvider>
        <QueryClientProvider client={qc}>
          <AuditLogsPage />
        </QueryClientProvider>
      </AuthProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('login_success')).toBeInTheDocument();
      expect(screen.getByText('admin@pharmatrack.test')).toBeInTheDocument();
    });
  });

  it('submits updated profile fields on ProfilePage', async () => {
    setAuthRole('pharmacist');
    const spy = vi.spyOn(authService, 'updateProfile').mockResolvedValueOnce({
      message: 'Profile updated successfully.',
      user: {
        id: 'u-test',
        email: 'user@pharmatrack.test',
        first_name: 'Alex',
        last_name: 'Morgan',
        full_name: 'Alex Morgan',
        role: 'pharmacist',
        is_active: true,
        is_verified: true,
        phone: '555-0199',
        department: 'Clinical Supply',
      },
    });

    render(
      <AuthProvider>
        <ProfilePage />
      </AuthProvider>,
    );

    fireEvent.change(screen.getByLabelText(/first name/i), { target: { value: 'Alex' } });
    fireEvent.submit(screen.getByRole('button', { name: /save changes/i }).closest('form')!);

    await waitFor(() => {
      expect(spy).toHaveBeenCalledTimes(1);
      expect(screen.getByText('Profile updated successfully.')).toBeInTheDocument();
    });
  });
});
