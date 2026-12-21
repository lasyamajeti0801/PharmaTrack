import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Lock, ShoppingCart, XCircle } from 'lucide-react';
import { useState } from 'react';

import { EmptyState } from '@/components/common/EmptyState';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { distributionService } from '@/services/distributionService';

const ORDER_BADGES: Record<string, 'success' | 'warning' | 'danger' | 'secondary'> = {
  delivered: 'success',
  approved: 'success',
  reserved: 'success',
  shipped: 'secondary',
  submitted: 'warning',
  draft: 'secondary',
  cancelled: 'danger',
  returned: 'warning',
};

export function OrdersPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState('');
  const [banner, setBanner] = useState('');

  const analyticsQuery = useQuery({
    queryKey: ['distribution-analytics'],
    queryFn: () => distributionService.getAnalytics(),
    retry: false,
  });

  const ordersQuery = useQuery({
    queryKey: ['sales-orders-list', statusFilter],
    queryFn: () => distributionService.listSalesOrders({ status: statusFilter || undefined }),
    retry: false,
  });

  const approveMutation = useMutation({
    mutationFn: (id: string) => distributionService.approveOrder(id),
    onSuccess: (so) => {
      setBanner(`Sales order ${so.order_number} approved.`);
      queryClient.invalidateQueries({ queryKey: ['sales-orders-list'] });
      queryClient.invalidateQueries({ queryKey: ['distribution-analytics'] });
    },
  });

  const reserveMutation = useMutation({
    mutationFn: (id: string) => distributionService.reserveOrder(id),
    onSuccess: (so) => {
      setBanner(`FEFO stock reserved for ${so.order_number}.`);
      queryClient.invalidateQueries({ queryKey: ['sales-orders-list'] });
      queryClient.invalidateQueries({ queryKey: ['distribution-analytics'] });
    },
  });

  const cancelMutation = useMutation({
    mutationFn: (id: string) => distributionService.cancelOrder(id),
    onSuccess: (so) => {
      setBanner(`Sales order ${so.order_number} cancelled.`);
      queryClient.invalidateQueries({ queryKey: ['sales-orders-list'] });
      queryClient.invalidateQueries({ queryKey: ['distribution-analytics'] });
    },
  });

  const kpis = analyticsQuery.data;
  const orders = ordersQuery.data?.results ?? [];

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Sales Orders</CardDescription>
            <CardTitle className="text-2xl">{kpis?.total_orders ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Active Order Value</CardDescription>
            <CardTitle className="text-2xl text-teal">
              ${kpis?.total_order_value ?? '0.00'}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>In-Transit Shipments</CardDescription>
            <CardTitle className="text-2xl">{kpis?.in_transit_shipments ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>On-Time Delivery SLA</CardDescription>
            <CardTitle className="text-2xl text-emerald-600">
              {kpis?.on_time_delivery_rate_pct ?? 100}%
            </CardTitle>
          </CardHeader>
        </Card>
      </div>

      {banner && (
        <div
          role="status"
          className="rounded-md border border-teal/30 bg-teal/10 px-4 py-2 text-sm text-teal"
        >
          {banner}
        </div>
      )}

      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <ShoppingCart className="h-5 w-5 text-teal" />
              Sales Orders & Distribution Analytics
            </CardTitle>
            <CardDescription>
              Customer credit checks, FEFO stock reservation, and pharmacy dispatch pipeline.
            </CardDescription>
          </div>
          <select
            aria-label="Filter order status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-9 rounded-md border bg-background px-3 text-sm"
          >
            <option value="">All Order Statuses</option>
            <option value="draft">Draft</option>
            <option value="submitted">Submitted</option>
            <option value="approved">Approved</option>
            <option value="reserved">Reserved</option>
            <option value="shipped">Shipped</option>
            <option value="delivered">Delivered</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </CardHeader>

        <CardContent>
          {ordersQuery.isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : ordersQuery.isError || orders.length === 0 ? (
            <EmptyState
              icon={ShoppingCart}
              title="No Sales Orders Loaded"
              description="Verified pharmacy orders and reservation workflows will appear here."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b text-xs uppercase text-muted-foreground">
                  <tr>
                    <th className="py-2 pr-4">Order #</th>
                    <th className="py-2 pr-4">Pharmacy Customer</th>
                    <th className="py-2 pr-4">Warehouse</th>
                    <th className="py-2 pr-4">Total</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {orders.map((so) => (
                    <tr key={so.id}>
                      <td className="py-3 pr-4 font-mono text-xs font-semibold">
                        {so.order_number}
                      </td>
                      <td className="py-3 pr-4">
                        <p className="font-medium">{so.customer_name}</p>
                        <p className="font-mono text-xs text-muted-foreground">
                          {so.customer_code}
                        </p>
                      </td>
                      <td className="py-3 pr-4">{so.warehouse_code}</td>
                      <td className="py-3 pr-4 font-semibold">${so.total_amount}</td>
                      <td className="py-3 pr-4">
                        <Badge variant={ORDER_BADGES[so.status] ?? 'secondary'}>{so.status}</Badge>
                      </td>
                      <td className="py-3">
                        <div className="flex flex-wrap gap-2">
                          {(so.status === 'draft' || so.status === 'submitted') && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => approveMutation.mutate(so.id)}
                            >
                              <CheckCircle2 className="mr-1 h-3.5 w-3.5" />
                              Approve
                            </Button>
                          )}
                          {so.status === 'approved' && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => reserveMutation.mutate(so.id)}
                            >
                              <Lock className="mr-1 h-3.5 w-3.5" />
                              Reserve Stock
                            </Button>
                          )}
                          {!['shipped', 'delivered', 'cancelled', 'returned'].includes(
                            so.status,
                          ) && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => cancelMutation.mutate(so.id)}
                            >
                              <XCircle className="mr-1 h-3.5 w-3.5" />
                              Cancel
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
