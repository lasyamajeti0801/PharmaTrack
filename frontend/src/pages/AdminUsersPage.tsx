import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Search, UserPlus, Users } from 'lucide-react';
import { useState } from 'react';

import { RoleGuard } from '@/components/auth/RoleGuard';
import { EmptyState } from '@/components/common/EmptyState';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { usersService } from '@/services/usersService';

export function AdminUsersPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('');

  const usersQuery = useQuery({
    queryKey: ['admin-users', search, roleFilter],
    queryFn: () =>
      usersService.listUsers({
        search: search || undefined,
        role: roleFilter || undefined,
      }),
    retry: false,
  });

  const toggleMutation = useMutation({
    mutationFn: (id: string) => usersService.toggleActive(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['admin-users'] });
    },
  });

  return (
    <RoleGuard allowedRoles={['super_admin']}>
      <Card>
        <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Users className="h-5 w-5 text-teal" />
              Users & Role Administration
            </CardTitle>
            <CardDescription>
              Manage enterprise accounts, RBAC role assignments, and active status.
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search users..."
                aria-label="Search users"
                className="h-9 rounded-md border bg-background pl-8 pr-3 text-sm"
              />
            </div>
            <select
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value)}
              aria-label="Filter by role"
              className="h-9 rounded-md border bg-background px-2 text-sm"
            >
              <option value="">All Roles</option>
              <option value="super_admin">Super Admin</option>
              <option value="pharmacist">Pharmacist</option>
              <option value="warehouse_manager">Warehouse Manager</option>
              <option value="supplier">Supplier</option>
              <option value="distributor">Distributor</option>
              <option value="finance_manager">Finance Manager</option>
              <option value="qc_officer">QC Officer</option>
              <option value="auditor">Auditor</option>
            </select>
          </div>
        </CardHeader>

        <CardContent>
          {usersQuery.isLoading ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : usersQuery.isError || !usersQuery.data?.results.length ? (
            <EmptyState
              icon={UserPlus}
              title="No User Accounts Loaded"
              description="Sign in as Super Admin with a connected backend to view and manage user accounts."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b text-xs uppercase text-muted-foreground">
                  <tr>
                    <th className="py-2 pr-4">User</th>
                    <th className="py-2 pr-4">Role</th>
                    <th className="py-2 pr-4">Department</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {usersQuery.data.results.map((u) => (
                    <tr key={u.id}>
                      <td className="py-3 pr-4">
                        <p className="font-medium">{u.full_name}</p>
                        <p className="text-xs text-muted-foreground">{u.email}</p>
                      </td>
                      <td className="py-3 pr-4">
                        <Badge variant="outline">{u.role.replace('_', ' ')}</Badge>
                      </td>
                      <td className="py-3 pr-4 text-muted-foreground">{u.department || '—'}</td>
                      <td className="py-3 pr-4">
                        <Badge variant={u.is_active ? 'success' : 'danger'}>
                          {u.is_active ? 'Active' : 'Inactive'}
                        </Badge>
                      </td>
                      <td className="py-3 text-right">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => toggleMutation.mutate(u.id)}
                          disabled={toggleMutation.isPending}
                        >
                          {u.is_active ? 'Deactivate' : 'Activate'}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </RoleGuard>
  );
}
