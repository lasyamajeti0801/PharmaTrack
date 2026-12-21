import { useQuery } from '@tanstack/react-query';
import { ShieldAlert } from 'lucide-react';
import { useState } from 'react';

import { RoleGuard } from '@/components/auth/RoleGuard';
import { EmptyState } from '@/components/common/EmptyState';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { apiClient } from '@/lib/apiClient';
import type { PaginatedResponse } from '@/types/api';

interface AuditLogEntry {
  id: string;
  actor_email: string;
  event_type: string;
  success: boolean;
  ip_address: string | null;
  created_at: string;
}

export function AuditLogsPage() {
  const [eventFilter, setEventFilter] = useState('');

  const auditQuery = useQuery({
    queryKey: ['audit-logs', eventFilter],
    queryFn: async () => {
      const { data } = await apiClient.get<PaginatedResponse<AuditLogEntry>>('/audit-logs/', {
        params: { event_type: eventFilter || undefined },
      });
      return data;
    },
    retry: false,
  });

  return (
    <RoleGuard allowedRoles={['super_admin', 'auditor']}>
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <ShieldAlert className="h-5 w-5 text-teal" />
              Security & Authentication Audit Logs
            </CardTitle>
            <CardDescription>
              Immutable trail of authentication attempts, token revocations, and admin changes.
            </CardDescription>
          </div>
          <select
            value={eventFilter}
            onChange={(e) => setEventFilter(e.target.value)}
            aria-label="Filter by event type"
            className="h-9 rounded-md border bg-background px-2 text-sm"
          >
            <option value="">All Events</option>
            <option value="login_success">Login Success</option>
            <option value="login_failed">Login Failed</option>
            <option value="logout">Logout</option>
            <option value="user_status_toggled">User Status Toggled</option>
          </select>
        </CardHeader>
        <CardContent>
          {auditQuery.isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : auditQuery.isError || !auditQuery.data?.results.length ? (
            <EmptyState
              icon={ShieldAlert}
              title="No Audit Records Loaded"
              description="Authenticate as Super Admin or Auditor with a live backend to inspect audit events."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b text-xs uppercase text-muted-foreground">
                  <tr>
                    <th className="py-2 pr-4">Event</th>
                    <th className="py-2 pr-4">Actor</th>
                    <th className="py-2 pr-4">Outcome</th>
                    <th className="py-2 pr-4">IP Address</th>
                    <th className="py-2">Timestamp</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {auditQuery.data.results.map((entry) => (
                    <tr key={entry.id}>
                      <td className="py-2.5 pr-4 font-medium">{entry.event_type}</td>
                      <td className="py-2.5 pr-4">{entry.actor_email || 'anonymous'}</td>
                      <td className="py-2.5 pr-4">
                        <Badge variant={entry.success ? 'success' : 'danger'}>
                          {entry.success ? 'Success' : 'Failure'}
                        </Badge>
                      </td>
                      <td className="py-2.5 pr-4 text-muted-foreground">
                        {entry.ip_address || '—'}
                      </td>
                      <td className="py-2.5 text-muted-foreground">
                        {new Date(entry.created_at).toLocaleString()}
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
