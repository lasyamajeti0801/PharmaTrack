import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';

import { SidebarNav } from './SidebarNav';

describe('SidebarNav', () => {
  it('renders full administration links for super_admin', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <SidebarNav collapsed={false} role="super_admin" />
      </MemoryRouter>,
    );

    expect(screen.getByText('Dashboard')).toBeInTheDocument();
    expect(screen.getByText('Users & Roles')).toBeInTheDocument();
    expect(screen.getByText('Audit Logs')).toBeInTheDocument();
    expect(screen.getByText('Medicines')).toBeInTheDocument();
  });

  it('filters navigation items based on role permissions', () => {
    render(
      <MemoryRouter initialEntries={['/billing']}>
        <SidebarNav collapsed={false} role="finance_manager" />
      </MemoryRouter>,
    );

    expect(screen.getByText('Billing & Invoices')).toBeInTheDocument();
    expect(screen.getByText('Financial Reports')).toBeInTheDocument();
    expect(screen.queryByText('Users & Roles')).not.toBeInTheDocument();
    expect(screen.queryByText('Cold Chain & QC')).not.toBeInTheDocument();
  });

  it('hides text labels when collapsed', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <SidebarNav collapsed={true} role="super_admin" />
      </MemoryRouter>,
    );

    expect(screen.queryByText('PharmaTrack')).not.toBeInTheDocument();
    expect(screen.getByTitle('Dashboard')).toBeInTheDocument();
  });
});
