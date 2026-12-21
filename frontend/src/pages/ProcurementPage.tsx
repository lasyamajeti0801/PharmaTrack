import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ClipboardCheck, Download, FileSpreadsheet, Send } from 'lucide-react';
import { useState } from 'react';

import { EmptyState } from '@/components/common/EmptyState';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { procurementService } from '@/services/procurementService';

const STATUS_BADGE: Record<string, 'success' | 'warning' | 'danger' | 'secondary'> = {
  received: 'success',
  approved: 'success',
  ordered: 'secondary',
  pending_approval: 'warning',
  partially_received: 'warning',
  cancelled: 'danger',
  draft: 'secondary',
};

export function ProcurementPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState('');
  const [banner, setBanner] = useState('');

  const reportQuery = useQuery({
    queryKey: ['procurement-report'],
    queryFn: () => procurementService.getProcurementReport(),
    retry: false,
  });

  const ordersQuery = useQuery({
    queryKey: ['purchase-orders', statusFilter],
    queryFn: () => procurementService.listPurchaseOrders({ status: statusFilter || undefined }),
    retry: false,
  });

  const approveMutation = useMutation({
    mutationFn: (id: string) => procurementService.approvePurchaseOrder(id),
    onSuccess: (po) => {
      setBanner(`Purchase order ${po.po_number} approved.`);
      queryClient.invalidateQueries({ queryKey: ['purchase-orders'] });
      queryClient.invalidateQueries({ queryKey: ['procurement-report'] });
    },
  });

  const dispatchMutation = useMutation({
    mutationFn: (id: string) => procurementService.dispatchPurchaseOrder(id),
    onSuccess: (po) => {
      setBanner(`Purchase order ${po.po_number} dispatched to supplier.`);
      queryClient.invalidateQueries({ queryKey: ['purchase-orders'] });
      queryClient.invalidateQueries({ queryKey: ['procurement-report'] });
    },
  });

  const report = reportQuery.data;
  const orders = ordersQuery.data?.results ?? [];

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Purchase Orders</CardDescription>
            <CardTitle className="text-2xl">{report?.total_orders ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Committed Spend</CardDescription>
            <CardTitle className="text-2xl">${report?.total_spend ?? '0.00'}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Settled Payments</CardDescription>
            <CardTitle className="text-2xl text-teal">${report?.total_paid ?? '0.00'}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Outstanding Payables</CardDescription>
            <CardTitle className="text-2xl text-amber-600">
              ${report?.outstanding_payables ?? '0.00'}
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
              <FileSpreadsheet className="h-5 w-5 text-teal" />
              Procurement & Purchase Order Register
            </CardTitle>
            <CardDescription>
              Requisitions, financial approvals, vendor dispatches, and procurement spend reports.
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Filter PO status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="h-9 rounded-md border bg-background px-3 text-sm"
            >
              <option value="">All Statuses</option>
              <option value="draft">Draft</option>
              <option value="pending_approval">Pending Approval</option>
              <option value="approved">Approved</option>
              <option value="ordered">Ordered</option>
              <option value="partially_received">Partially Received</option>
              <option value="received">Received</option>
            </select>
            <a
              href="/api/v1/purchase-orders/export-csv/"
              className="inline-flex h-9 items-center rounded-md border px-3 text-sm font-medium hover:bg-muted"
            >
              <Download className="mr-1.5 h-4 w-4" />
              Export CSV
            </a>
          </div>
        </CardHeader>

        <CardContent>
          {ordersQuery.isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : ordersQuery.isError || orders.length === 0 ? (
            <EmptyState
              icon={FileSpreadsheet}
              title="No Purchase Orders Found"
              description="Create purchase requisitions or generate supplier POs to track inbound stock."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b text-xs uppercase text-muted-foreground">
                  <tr>
                    <th className="py-2 pr-4">PO Number</th>
                    <th className="py-2 pr-4">Supplier</th>
                    <th className="py-2 pr-4">Warehouse</th>
                    <th className="py-2 pr-4">Total Amount</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {orders.map((po) => (
                    <tr key={po.id}>
                      <td className="py-3 pr-4 font-mono text-xs font-semibold">{po.po_number}</td>
                      <td className="py-3 pr-4">
                        <p className="font-medium">{po.supplier_name}</p>
                        <p className="font-mono text-xs text-muted-foreground">
                          {po.supplier_code}
                        </p>
                      </td>
                      <td className="py-3 pr-4">{po.warehouse_code}</td>
                      <td className="py-3 pr-4 font-semibold">${po.total_amount}</td>
                      <td className="py-3 pr-4">
                        <Badge variant={STATUS_BADGE[po.status] ?? 'secondary'}>{po.status}</Badge>
                      </td>
                      <td className="py-3">
                        <div className="flex gap-2">
                          {(po.status === 'draft' || po.status === 'pending_approval') && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => approveMutation.mutate(po.id)}
                            >
                              <ClipboardCheck className="mr-1 h-3.5 w-3.5" />
                              Approve
                            </Button>
                          )}
                          {po.status === 'approved' && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => dispatchMutation.mutate(po.id)}
                            >
                              <Send className="mr-1 h-3.5 w-3.5" />
                              Dispatch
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
