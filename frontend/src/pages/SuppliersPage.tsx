import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Building2, CheckCircle2, Plus, Search, ShieldOff } from 'lucide-react';
import { type FormEvent, useState } from 'react';

import { EmptyState } from '@/components/common/EmptyState';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { suppliersService } from '@/services/suppliersService';

export function SuppliersPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [approvalFilter, setApprovalFilter] = useState<'all' | 'approved' | 'pending'>('all');
  const [showForm, setShowForm] = useState(false);
  const [banner, setBanner] = useState('');
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [licenseNumber, setLicenseNumber] = useState('');
  const [email, setEmail] = useState('');

  const suppliersQuery = useQuery({
    queryKey: ['suppliers-list', search, approvalFilter],
    queryFn: () =>
      suppliersService.listSuppliers({
        search: search || undefined,
        is_approved:
          approvalFilter === 'approved' ? true : approvalFilter === 'pending' ? false : undefined,
      }),
    retry: false,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      suppliersService.createSupplier({
        code,
        name,
        license_number: licenseNumber,
        email,
      }),
    onSuccess: (created) => {
      setBanner(`Supplier ${created.code} registered for compliance review.`);
      setShowForm(false);
      setCode('');
      setName('');
      setLicenseNumber('');
      setEmail('');
      queryClient.invalidateQueries({ queryKey: ['suppliers-list'] });
    },
  });

  const approveMutation = useMutation({
    mutationFn: (id: string) => suppliersService.approveSupplier(id),
    onSuccess: (sup) => {
      setBanner(`Supplier ${sup.code} approved.`);
      queryClient.invalidateQueries({ queryKey: ['suppliers-list'] });
    },
  });

  const suspendMutation = useMutation({
    mutationFn: (id: string) => suppliersService.suspendSupplier(id),
    onSuccess: (sup) => {
      setBanner(`Supplier ${sup.code} suspended.`);
      queryClient.invalidateQueries({ queryKey: ['suppliers-list'] });
    },
  });

  const suppliers = suppliersQuery.data?.results ?? [];
  const approvedCount = suppliers.filter((s) => s.is_approved).length;
  const pendingCount = suppliers.filter((s) => !s.is_approved).length;

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!code || !name || !licenseNumber || !email) return;
    createMutation.mutate();
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Suppliers</CardDescription>
            <CardTitle className="text-2xl">{suppliersQuery.data?.count ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Approved Vendors</CardDescription>
            <CardTitle className="text-2xl text-teal">{approvedCount}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Pending Compliance Review</CardDescription>
            <CardTitle className="text-2xl text-amber-600">{pendingCount}</CardTitle>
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
              <Building2 className="h-5 w-5 text-teal" />
              Supplier Directory & Compliance
            </CardTitle>
            <CardDescription>
              Licensed pharmaceutical vendors, GMP approvals, lead times, and catalog offerings.
            </CardDescription>
          </div>
          <Button type="button" size="sm" onClick={() => setShowForm((prev) => !prev)}>
            <Plus className="mr-1 h-4 w-4" />
            Register Supplier
          </Button>
        </CardHeader>

        <CardContent className="space-y-4">
          {showForm && (
            <form
              onSubmit={handleSubmit}
              className="grid gap-3 rounded-lg border bg-muted/30 p-4 sm:grid-cols-2 lg:grid-cols-5"
            >
              <input
                type="text"
                placeholder="Supplier Code (e.g. SUP-01)"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                required
                className="h-9 rounded-md border bg-background px-3 text-sm"
              />
              <input
                type="text"
                placeholder="Legal Entity Name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                className="h-9 rounded-md border bg-background px-3 text-sm"
              />
              <input
                type="text"
                placeholder="License Number"
                value={licenseNumber}
                onChange={(e) => setLicenseNumber(e.target.value)}
                required
                className="h-9 rounded-md border bg-background px-3 text-sm"
              />
              <input
                type="email"
                placeholder="Compliance Email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="h-9 rounded-md border bg-background px-3 text-sm"
              />
              <Button type="submit" size="sm" disabled={createMutation.isPending}>
                Save Supplier
              </Button>
            </form>
          )}

          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <div className="relative flex-1">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search supplier code, name, or license..."
                aria-label="Search suppliers"
                className="h-9 w-full rounded-md border bg-background pl-8 pr-3 text-sm"
              />
            </div>
            <select
              aria-label="Filter by approval status"
              value={approvalFilter}
              onChange={(e) => setApprovalFilter(e.target.value as 'all' | 'approved' | 'pending')}
              className="h-9 rounded-md border bg-background px-3 text-sm"
            >
              <option value="all">All Suppliers</option>
              <option value="approved">Approved Only</option>
              <option value="pending">Pending Approval</option>
            </select>
          </div>

          {suppliersQuery.isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : suppliersQuery.isError || suppliers.length === 0 ? (
            <EmptyState
              icon={Building2}
              title="No Suppliers Found"
              description="Register an approved pharmaceutical supplier or clear search filters."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b text-xs uppercase text-muted-foreground">
                  <tr>
                    <th className="py-2 pr-4">Supplier</th>
                    <th className="py-2 pr-4">License</th>
                    <th className="py-2 pr-4">Lead Time</th>
                    <th className="py-2 pr-4">Reliability</th>
                    <th className="py-2 pr-4">Offerings</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {suppliers.map((sup) => (
                    <tr key={sup.id}>
                      <td className="py-3 pr-4">
                        <p className="font-medium">{sup.name}</p>
                        <p className="font-mono text-xs text-muted-foreground">
                          {sup.code} · {sup.email}
                        </p>
                      </td>
                      <td className="py-3 pr-4 font-mono text-xs">{sup.license_number}</td>
                      <td className="py-3 pr-4">{sup.lead_time_days}d</td>
                      <td className="py-3 pr-4 font-medium">{sup.reliability_score}%</td>
                      <td className="py-3 pr-4">{sup.offering_count}</td>
                      <td className="py-3 pr-4">
                        <Badge
                          variant={
                            !sup.is_active ? 'danger' : sup.is_approved ? 'success' : 'warning'
                          }
                        >
                          {!sup.is_active
                            ? 'Suspended'
                            : sup.is_approved
                              ? 'Approved'
                              : 'Pending Review'}
                        </Badge>
                      </td>
                      <td className="py-3">
                        {!sup.is_approved ? (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => approveMutation.mutate(sup.id)}
                          >
                            <CheckCircle2 className="mr-1 h-3.5 w-3.5" />
                            Approve
                          </Button>
                        ) : (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => suspendMutation.mutate(sup.id)}
                          >
                            <ShieldOff className="mr-1 h-3.5 w-3.5" />
                            Suspend
                          </Button>
                        )}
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
