import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it } from 'vitest';

import { AuthProvider } from '@/contexts/AuthContext';
import { tokenStorage } from '@/lib/apiClient';

import { RoleGuard } from './RoleGuard';

describe('RoleGuard', () => {
  afterEach(() => {
    window.localStorage.clear();
    tokenStorage.clear();
  });

  it('blocks unauthorized role and shows Access Restricted', () => {
    tokenStorage.setTokens('access', 'refresh');
    window.localStorage.setItem(
      'pharmatrack_auth_user',
      JSON.stringify({
        id: '1',
        email: 'fin@pharmatrack.io',
        first_name: 'Fin',
        last_name: 'Mgr',
        full_name: 'Fin Mgr',
        role: 'finance_manager',
        phone: '',
        department: 'Finance',
        is_verified: true,
        is_active: true,
      }),
    );

    render(
      <AuthProvider>
        <MemoryRouter>
          <RoleGuard allowedRoles={['warehouse_manager']}>
            <div>Warehouse Secret</div>
          </RoleGuard>
        </MemoryRouter>
      </AuthProvider>,
    );

    expect(screen.getByText('Access Restricted')).toBeInTheDocument();
    expect(screen.queryByText('Warehouse Secret')).not.toBeInTheDocument();
  });

  it('renders protected content for authorized role', () => {
    tokenStorage.setTokens('access', 'refresh');
    window.localStorage.setItem(
      'pharmatrack_auth_user',
      JSON.stringify({
        id: '2',
        email: 'wh@pharmatrack.io',
        first_name: 'Wh',
        last_name: 'Mgr',
        full_name: 'Wh Mgr',
        role: 'warehouse_manager',
        phone: '',
        department: 'Logistics',
        is_verified: true,
        is_active: true,
      }),
    );

    render(
      <AuthProvider>
        <MemoryRouter>
          <RoleGuard allowedRoles={['warehouse_manager']}>
            <div>Warehouse Operations</div>
          </RoleGuard>
        </MemoryRouter>
      </AuthProvider>,
    );

    expect(screen.getByText('Warehouse Operations')).toBeInTheDocument();
  });
});
