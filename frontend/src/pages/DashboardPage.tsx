import { useQuery } from '@tanstack/react-query';
import { Activity, ArrowRight, Boxes, ShieldCheck, Truck } from 'lucide-react';
import { Link } from 'react-router-dom';

import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { fetchHealthStatus } from '@/services/systemService';

export function DashboardPage() {
  const healthQuery = useQuery({
    queryKey: ['system-health'],
    queryFn: fetchHealthStatus,
    retry: false,
  });

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Backend API Status</CardDescription>
            <CardTitle className="flex items-center gap-2 text-xl">
              <Activity className="h-5 w-5 text-teal" />
              {healthQuery.isLoading ? (
                <Skeleton className="h-6 w-24" />
              ) : healthQuery.isError ? (
                'Offline'
              ) : (
                'Healthy'
              )}
            </CardTitle>
          </CardHeader>
          <CardContent>
            {healthQuery.isError ? (
              <Badge variant="warning">API Unreachable in Standalone Mode</Badge>
            ) : (
              <Badge variant="success">Database: {healthQuery.data?.database ?? 'checking'}</Badge>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Inventory Control</CardDescription>
            <CardTitle className="flex items-center gap-2 text-xl">
              <Boxes className="h-5 w-5 text-navy dark:text-teal-light" />
              FEFO Ready
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Link
              to="/inventory"
              className="inline-flex items-center gap-1 text-sm font-medium text-teal hover:underline"
            >
              Open Inventory <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Distribution Network</CardDescription>
            <CardTitle className="flex items-center gap-2 text-xl">
              <Truck className="h-5 w-5 text-navy dark:text-teal-light" />
              Multi-Warehouse
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Link
              to="/shipments"
              className="inline-flex items-center gap-1 text-sm font-medium text-teal hover:underline"
            >
              Track Shipments <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Compliance & Governance</CardDescription>
            <CardTitle className="flex items-center gap-2 text-xl">
              <ShieldCheck className="h-5 w-5 text-emerald-600" />
              8 RBAC Roles
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Link
              to="/admin/audit-logs"
              className="inline-flex items-center gap-1 text-sm font-medium text-teal hover:underline"
            >
              View Audit Logs <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
