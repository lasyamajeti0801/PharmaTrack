import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertOctagon, ShieldCheck, Thermometer } from 'lucide-react';
import { useState } from 'react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { analyticsService } from '@/services/analyticsService';
import { batchesService } from '@/services/batchesService';
import { inventoryService } from '@/services/inventoryService';

export function QualityPage() {
  const queryClient = useQueryClient();
  const [warehouseId, setWarehouseId] = useState('');
  const [sensorId, setSensorId] = useState('SNS-COLD-01');
  const [temperature, setTemperature] = useState('4.50');
  const [humidity, setHumidity] = useState('45.00');
  const [notes, setNotes] = useState('');
  const [banner, setBanner] = useState<{ kind: 'ok' | 'alert'; text: string } | null>(null);

  const summaryQuery = useQuery({
    queryKey: ['cold-chain-summary'],
    queryFn: () => analyticsService.getTemperatureSummary(),
    retry: false,
  });

  const logsQuery = useQuery({
    queryKey: ['cold-chain-logs'],
    queryFn: () => analyticsService.listTemperatureLogs(),
    retry: false,
  });

  const warehousesQuery = useQuery({
    queryKey: ['quality-warehouses'],
    queryFn: () => inventoryService.listWarehouses(),
    retry: false,
  });

  const recallsQuery = useQuery({
    queryKey: ['quality-recalls'],
    queryFn: () => batchesService.listRecalls(),
    retry: false,
  });

  const damagedQuery = useQuery({
    queryKey: ['quality-damaged-stock'],
    queryFn: () => batchesService.listDamagedStock(),
    retry: false,
  });

  const selectedWarehouse = warehouseId || warehousesQuery.data?.results?.[0]?.id || '';

  const logMutation = useMutation({
    mutationFn: () =>
      analyticsService.recordTemperature({
        warehouse: selectedWarehouse,
        sensor_id: sensorId,
        temperature_celsius: temperature,
        humidity_pct: humidity || undefined,
        notes,
      }),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['cold-chain-summary'] });
      queryClient.invalidateQueries({ queryKey: ['cold-chain-logs'] });
      if (created.is_excursion) {
        setBanner({
          kind: 'alert',
          text: `Cold-chain excursion logged on ${created.sensor_id} (${created.temperature_celsius}C)!`,
        });
      } else {
        setBanner({
          kind: 'ok',
          text: `Telemetry recorded for ${created.sensor_id}.`,
        });
      }
      setNotes('');
    },
    onError: () =>
      setBanner({ kind: 'alert', text: 'Unable to submit temperature telemetry reading.' }),
  });

  const summary = summaryQuery.data;

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Sensor Readings</CardDescription>
            <CardTitle className="text-2xl">{summary?.total_readings ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Temperature Excursions</CardDescription>
            <CardTitle className="text-2xl text-rose-600">
              {summary?.excursion_count ?? 0}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center gap-1.5">
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
              Cold-Chain Compliance
            </CardDescription>
            <CardTitle className="text-2xl text-emerald-600">
              {summary?.compliance_rate_pct ?? 100}%
            </CardTitle>
          </CardHeader>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Thermometer className="h-5 w-5 text-teal" />
            Record Cold-Chain Telemetry Reading
          </CardTitle>
          <CardDescription>
            Readings outside 2.00C - 8.00C trigger critical QC and warehouse alerts automatically.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            className="grid gap-3 md:grid-cols-6"
            onSubmit={(e) => {
              e.preventDefault();
              if (selectedWarehouse) {
                logMutation.mutate();
              }
            }}
          >
            <select
              aria-label="Warehouse"
              value={selectedWarehouse}
              onChange={(e) => setWarehouseId(e.target.value)}
              className="rounded-md border border-border bg-card px-2.5 py-2 text-sm text-foreground"
            >
              {(warehousesQuery.data?.results ?? []).map((wh) => (
                <option key={wh.id} value={wh.id}>
                  {wh.code} — {wh.name}
                </option>
              ))}
            </select>
            <input
              aria-label="Sensor ID"
              placeholder="Sensor ID"
              value={sensorId}
              onChange={(e) => setSensorId(e.target.value)}
              required
              className="rounded-md border border-border bg-card px-2.5 py-2 text-sm text-foreground"
            />
            <input
              aria-label="Temperature Celsius"
              type="number"
              step="0.01"
              placeholder="Temp (C)"
              value={temperature}
              onChange={(e) => setTemperature(e.target.value)}
              required
              className="rounded-md border border-border bg-card px-2.5 py-2 text-sm text-foreground"
            />
            <input
              aria-label="Humidity Percent"
              type="number"
              step="0.01"
              placeholder="Humidity (%)"
              value={humidity}
              onChange={(e) => setHumidity(e.target.value)}
              className="rounded-md border border-border bg-card px-2.5 py-2 text-sm text-foreground"
            />
            <input
              aria-label="Notes"
              placeholder="Optional notes"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="rounded-md border border-border bg-card px-2.5 py-2 text-sm text-foreground"
            />
            <Button type="submit" disabled={!selectedWarehouse || logMutation.isPending}>
              Log Reading
            </Button>
          </form>
          {banner && (
            <p
              className={`mt-3 text-sm font-medium ${
                banner.kind === 'alert' ? 'text-rose-600' : 'text-emerald-600'
              }`}
            >
              {banner.text}
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Recent Cold-Chain Sensor Logs</CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border text-xs uppercase text-muted-foreground">
                <th className="py-2 pr-4">Sensor</th>
                <th className="py-2 pr-4">Warehouse</th>
                <th className="py-2 pr-4">Temp (C)</th>
                <th className="py-2 pr-4">Allowed Band</th>
                <th className="py-2 pr-4">Status</th>
                <th className="py-2">Notes</th>
              </tr>
            </thead>
            <tbody>
              {(logsQuery.data?.results ?? []).map((row) => (
                <tr key={row.id} className="border-b border-border/60">
                  <td className="py-2.5 pr-4 font-mono text-xs">{row.sensor_id}</td>
                  <td className="py-2.5 pr-4">{row.warehouse_code}</td>
                  <td className="py-2.5 pr-4 font-semibold">{row.temperature_celsius}C</td>
                  <td className="py-2.5 pr-4 text-xs text-muted-foreground">
                    {row.min_threshold_c}C - {row.max_threshold_c}C
                  </td>
                  <td className="py-2.5 pr-4">
                    <Badge variant={row.is_excursion ? 'danger' : 'success'}>
                      {row.is_excursion ? 'EXCURSION' : 'OK'}
                    </Badge>
                  </td>
                  <td className="py-2.5 text-muted-foreground">{row.notes || '—'}</td>
                </tr>
              ))}
              {(logsQuery.data?.results ?? []).length === 0 && (
                <tr>
                  <td colSpan={6} className="py-4 text-center text-muted-foreground">
                    No temperature readings recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <AlertOctagon className="h-5 w-5 text-rose-600" />
              Active Medicine Recalls
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {(recallsQuery.data?.results ?? []).map((rec) => (
              <div
                key={rec.id}
                className="flex items-center justify-between rounded-lg border border-border p-3"
              >
                <div>
                  <p className="font-semibold">
                    {rec.recall_number} — {rec.medicine_sku}
                  </p>
                  <p className="text-xs text-muted-foreground">{rec.reason}</p>
                </div>
                <Badge variant="danger">{rec.severity}</Badge>
              </div>
            ))}
            {(recallsQuery.data?.results ?? []).length === 0 && (
              <p className="text-muted-foreground">No active medicine recalls.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Damaged Stock Incident Log</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {(damagedQuery.data?.results ?? []).map((dmg) => (
              <div
                key={dmg.id}
                className="flex items-center justify-between rounded-lg border border-border p-3"
              >
                <div>
                  <p className="font-semibold">
                    {dmg.report_number} — Batch {dmg.batch_number}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {dmg.quantity_damaged} units ({dmg.cause})
                  </p>
                </div>
                <Badge variant="warning">{dmg.disposal_status}</Badge>
              </div>
            ))}
            {(damagedQuery.data?.results ?? []).length === 0 && (
              <p className="text-muted-foreground">No damaged stock reports recorded.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
