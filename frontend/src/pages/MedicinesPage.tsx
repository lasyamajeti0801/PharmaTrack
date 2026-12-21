import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Package, Plus, QrCode, Search, ThermometerSnowflake } from 'lucide-react';
import React, { useState } from 'react';

import { EmptyState } from '@/components/common/EmptyState';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { productsService } from '@/services/productsService';

export function MedicinesPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [storageFilter, setStorageFilter] = useState('');
  const [coldChainOnly, setColdChainOnly] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [scanCode, setScanCode] = useState('');
  const [scanResult, setScanResult] = useState<string | null>(null);
  const [sku, setSku] = useState('');
  const [brandName, setBrandName] = useState('');
  const [genericName, setGenericName] = useState('');
  const [strength, setStrength] = useState('');
  const [unitPrice, setUnitPrice] = useState('10.00');

  const medicinesQuery = useQuery({
    queryKey: ['medicines', page, search, storageFilter, coldChainOnly],
    queryFn: () =>
      productsService.listMedicines({
        page,
        search: search || undefined,
        storage_condition: storageFilter || undefined,
        cold_chain_required: coldChainOnly ? true : undefined,
      }),
    retry: false,
  });

  const deactivateMutation = useMutation({
    mutationFn: (id: string) => productsService.deactivateMedicine(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['medicines'] });
    },
  });

  const medicines = medicinesQuery.data?.results ?? [];
  const coldChainCount = medicines.filter((m) => m.cold_chain_required).length;

  const handleToggleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    setShowCreate(false);
  };

  const handleScanLookup = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!scanCode.trim()) return;
    try {
      const med = await productsService.scanMedicine(scanCode.trim());
      setScanResult(`Matched: ${med.brand_name} (${med.sku}) — $${med.unit_price}`);
    } catch {
      setScanResult('No matching medicine found for scanned code.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Catalog SKUs</CardDescription>
            <CardTitle className="text-2xl">{medicinesQuery.data?.count ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Cold-Chain Products (Page)</CardDescription>
            <CardTitle className="flex items-center gap-2 text-2xl">
              <ThermometerSnowflake className="h-5 w-5 text-teal" />
              {coldChainCount}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Catalog Actions</CardDescription>
            <CardContent className="p-0 pt-1">
              <Button size="sm" onClick={() => setShowCreate((prev) => !prev)} className="gap-1.5">
                <Plus className="h-4 w-4" />
                {showCreate ? 'Close Form' : 'New Medicine'}
              </Button>
            </CardContent>
          </CardHeader>
        </Card>
      </div>

      {showCreate && (
        <Card>
          <CardHeader>
            <CardTitle>Register Pharmaceutical SKU</CardTitle>
            <CardDescription>
              Enter SKU metadata to register a medicine in the catalog.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleToggleCreate} className="grid gap-3 sm:grid-cols-3">
              <input
                placeholder="SKU (e.g. SKU-AMX-500)"
                value={sku}
                onChange={(e) => setSku(e.target.value)}
                className="h-9 rounded-md border bg-background px-3 text-sm"
              />
              <input
                placeholder="Brand Name"
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                className="h-9 rounded-md border bg-background px-3 text-sm"
              />
              <input
                placeholder="Generic Name"
                value={genericName}
                onChange={(e) => setGenericName(e.target.value)}
                className="h-9 rounded-md border bg-background px-3 text-sm"
              />
              <input
                placeholder="Strength (e.g. 500 mg)"
                value={strength}
                onChange={(e) => setStrength(e.target.value)}
                className="h-9 rounded-md border bg-background px-3 text-sm"
              />
              <input
                placeholder="Unit Price"
                value={unitPrice}
                onChange={(e) => setUnitPrice(e.target.value)}
                className="h-9 rounded-md border bg-background px-3 text-sm"
              />
              <Button type="submit" variant="secondary">
                Done
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Package className="h-5 w-5 text-teal" />
              Medicines Catalog
            </CardTitle>
            <CardDescription>
              Active pharmaceutical products, formulations, and storage profiles.
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
              <input
                type="search"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search SKU or name..."
                aria-label="Search medicines"
                className="h-9 rounded-md border bg-background pl-8 pr-3 text-sm"
              />
            </div>
            <select
              value={storageFilter}
              onChange={(e) => {
                setStorageFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by storage condition"
              className="h-9 rounded-md border bg-background px-2 text-sm"
            >
              <option value="">All Storage</option>
              <option value="ambient">Ambient</option>
              <option value="cool">Cool</option>
              <option value="refrigerated">Refrigerated</option>
              <option value="frozen">Frozen</option>
            </select>
            <form onSubmit={handleScanLookup} className="flex items-center gap-2">
              <div className="relative">
                <QrCode className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                <input
                  type="text"
                  value={scanCode}
                  onChange={(e) => setScanCode(e.target.value)}
                  placeholder="Scan barcode or QR..."
                  aria-label="Scan barcode or QR"
                  className="h-9 rounded-md border bg-background pl-8 pr-3 text-sm"
                />
              </div>
              <Button type="submit" size="sm" variant="outline">
                Lookup
              </Button>
            </form>
            <label className="flex items-center gap-1.5 text-xs font-medium">
              <input
                type="checkbox"
                checked={coldChainOnly}
                onChange={(e) => {
                  setColdChainOnly(e.target.checked);
                  setPage(1);
                }}
              />
              Cold Chain Only
            </label>
          </div>
        </CardHeader>
        <CardContent>
          {scanResult && (
            <div className="mb-4 rounded-md border bg-accent/40 px-3 py-2 text-sm">
              {scanResult}
            </div>
          )}
          {medicinesQuery.isLoading ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : medicinesQuery.isError || medicines.length === 0 ? (
            <EmptyState
              icon={Package}
              title="No Medicines Available"
              description="Connect to the backend API and register medicines to inspect the catalog."
            />
          ) : (
            <div className="space-y-4">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b text-xs uppercase text-muted-foreground">
                    <tr>
                      <th className="py-2 pr-4">SKU</th>
                      <th className="py-2 pr-4">Medicine</th>
                      <th className="py-2 pr-4">Category</th>
                      <th className="py-2 pr-4">Storage</th>
                      <th className="py-2 pr-4">Unit Price</th>
                      <th className="py-2 pr-4">Status</th>
                      <th className="py-2 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {medicines.map((med) => (
                      <tr key={med.id}>
                        <td className="py-3 pr-4 font-mono text-xs">{med.sku}</td>
                        <td className="py-3 pr-4">
                          <p className="font-medium">{med.brand_name}</p>
                          <p className="text-xs text-muted-foreground">
                            {med.generic_name} · {med.strength}
                          </p>
                        </td>
                        <td className="py-3 pr-4">{med.category_name}</td>
                        <td className="py-3 pr-4">
                          <Badge variant={med.cold_chain_required ? 'warning' : 'outline'}>
                            {med.cold_chain_required ? 'Cold Chain' : med.storage_condition}
                          </Badge>
                        </td>
                        <td className="py-3 pr-4 font-medium">${med.unit_price}</td>
                        <td className="py-3 pr-4">
                          <Badge variant={med.is_active ? 'success' : 'danger'}>
                            {med.is_active ? 'Active' : 'Inactive'}
                          </Badge>
                        </td>
                        <td className="py-3 text-right">
                          {med.is_active && (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => deactivateMutation.mutate(med.id)}
                              disabled={deactivateMutation.isPending}
                            >
                              Deactivate
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>
                  Page {medicinesQuery.data?.current_page ?? 1} of{' '}
                  {medicinesQuery.data?.total_pages ?? 1}
                </span>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={!medicinesQuery.data?.previous}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    Previous
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={!medicinesQuery.data?.next}
                    onClick={() => setPage((p) => p + 1)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
