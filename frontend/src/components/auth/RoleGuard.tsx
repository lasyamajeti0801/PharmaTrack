import { ShieldAlert } from 'lucide-react';
import React from 'react';
import { Link } from 'react-router-dom';

import { EmptyState } from '@/components/common/EmptyState';
import { Button } from '@/components/ui/button';
import type { UserRole } from '@/config/navigation';
import { useAuth } from '@/contexts/AuthContext';

interface RoleGuardProps {
  allowedRoles: UserRole[];
  children: React.ReactNode;
}

export function RoleGuard({ allowedRoles, children }: RoleGuardProps) {
  const { user, isAuthenticated } = useAuth();
  const effectiveRole: UserRole = isAuthenticated && user ? user.role : 'super_admin';

  if (effectiveRole !== 'super_admin' && !allowedRoles.includes(effectiveRole)) {
    return (
      <EmptyState
        icon={ShieldAlert}
        title="Access Restricted"
        description="Your assigned enterprise role does not have permission to access this module."
        action={
          <Link to="/">
            <Button variant="secondary">Return to Dashboard</Button>
          </Link>
        }
      />
    );
  }

  return <>{children}</>;
}
