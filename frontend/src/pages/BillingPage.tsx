import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertCircle, Ban, Download, Receipt } from 'lucide-react';
import { useState } from 'react';

import { EmptyState } from '@/components/common/EmptyState';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { billingService } from '@/services/billingService';

const INVOICE_BADGE: Record<string, 'success' | 'warning' | 'danger' | 'secondary'> = {
  paid: 'success',
  partially_paid: 'warning',
  issued: 'secondary',
  overdue: 'danger',
  void: 'danger',
  draft: 'secondary',
};

export function BillingPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState('');
  const [banner, setBanner] = useState('');

  const receivablesQuery = useQuery({
    queryKey: ['billing-receivables'],
    queryFn: () => billingService.getReceivables(),
    retry: false,
  });

  const invoicesQuery = useQuery({
    queryKey: ['invoices-list', statusFilter],
    queryFn: () => billingService.listInvoices({ status: statusFilter || undefined }),
    retry: false,
  });

  const voidMutation = useMutation({
    mutationFn: (id: string) => billingService.voidInvoice(id),
    onSuccess: (inv) => {
      setBanner(`Invoice ${inv.invoice_number} voided.`);
      queryClient.invalidateQueries({ queryKey: ['invoices-list'] });
      queryClient.invalidateQueries({ queryKey: ['billing-receivables'] });
    },
  });

  const overdueMutation = useMutation({
    mutationFn: () => billingService.flagOverdueInvoices(),
    onSuccess: (res) => {
      setBanner(`Flagged ${res.flagged_count} overdue invoice(s).`);
      queryClient.invalidateQueries({ queryKey: ['invoices-list'] });
      queryClient.invalidateQueries({ queryKey: ['billing-receivables'] });
    },
  });

  const ar = receivablesQuery.data;
  const invoices = invoicesQuery.data?.results ?? [];

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Open Accounts Receivable</CardDescription>
            <CardTitle className="text-2xl text-teal">${ar?.total_receivable ?? '0.00'}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Overdue Receivables</CardDescription>
            <CardTitle className="text-2xl text-red-600">
              ${ar?.overdue_receivable ?? '0.00'}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Open Invoices</CardDescription>
            <CardTitle className="text-2xl">{ar?.open_invoice_count ?? 0}</CardTitle>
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
              <Receipt className="h-5 w-5 text-teal" />
              Billing & Customer Invoices
            </CardTitle>
            <CardDescription>
              Taxed and discounted pharmacy invoices, payment balances, and printable PDF downloads.
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Filter invoice status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="h-9 rounded-md border bg-background px-3 text-sm"
            >
              <option value="">All Statuses</option>
              <option value="issued">Issued</option>
              <option value="partially_paid">Partially Paid</option>
              <option value="paid">Paid</option>
              <option value="overdue">Overdue</option>
              <option value="void">Void</option>
            </select>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => overdueMutation.mutate()}
            >
              <AlertCircle className="mr-1.5 h-4 w-4" />
              Flag Overdue
            </Button>
          </div>
        </CardHeader>

        <CardContent>
          {invoicesQuery.isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : invoicesQuery.isError || invoices.length === 0 ? (
            <EmptyState
              icon={Receipt}
              title="No Invoices Issued"
              description="Generate invoices from approved pharmacy sales orders to track collections."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b text-xs uppercase text-muted-foreground">
                  <tr>
                    <th className="py-2 pr-4">Invoice #</th>
                    <th className="py-2 pr-4">Customer</th>
                    <th className="py-2 pr-4">Due Date</th>
                    <th className="py-2 pr-4">Total</th>
                    <th className="py-2 pr-4">Balance Due</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {invoices.map((inv) => (
                    <tr key={inv.id}>
                      <td className="py-3 pr-4 font-mono text-xs font-semibold">
                        {inv.invoice_number}
                      </td>
                      <td className="py-3 pr-4">
                        <p className="font-medium">{inv.customer_name}</p>
                        <p className="font-mono text-xs text-muted-foreground">
                          {inv.customer_code}
                        </p>
                      </td>
                      <td className="py-3 pr-4">{inv.due_date}</td>
                      <td className="py-3 pr-4 font-semibold">${inv.total_amount}</td>
                      <td className="py-3 pr-4 font-medium">${inv.balance_due}</td>
                      <td className="py-3 pr-4">
                        <Badge variant={INVOICE_BADGE[inv.status] ?? 'secondary'}>
                          {inv.status}
                        </Badge>
                      </td>
                      <td className="py-3">
                        <div className="flex flex-wrap gap-2">
                          <a
                            href={`/api/v1/invoices/${inv.id}/download-pdf/`}
                            className="inline-flex h-8 items-center rounded-md border px-2.5 text-xs font-medium hover:bg-muted"
                          >
                            <Download className="mr-1 h-3.5 w-3.5" />
                            PDF
                          </a>
                          {Number(inv.amount_paid) === 0 && inv.status !== 'void' && (
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={() => voidMutation.mutate(inv.id)}
                            >
                              <Ban className="mr-1 h-3.5 w-3.5" />
                              Void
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
