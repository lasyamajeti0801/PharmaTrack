import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  AlertTriangle,
  BrainCircuit,
  Info,
  PackageCheck,
  ShieldAlert,
} from 'lucide-react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { analyticsService } from '@/services/analyticsService';

export function AnalyticsPage() {
  const [selectedSku, setSelectedSku] = useState<string>('');
  const [horizonDays, setHorizonDays] = useState<number>(30);

  const preprocessQuery = useQuery({
    queryKey: ['analytics-preprocess'],
    queryFn: () => analyticsService.getPreprocessSummary(),
    retry: false,
  });

  const activeSku = selectedSku || preprocessQuery.data?.skus_covered?.[0] || '';

  const forecastQuery = useQuery({
    queryKey: ['analytics-xgboost', activeSku, horizonDays],
    queryFn: () => analyticsService.getXgboostForecast(activeSku || undefined, horizonDays),
    enabled: !preprocessQuery.isLoading,
    retry: false,
  });

  const evalQuery = useQuery({
    queryKey: ['analytics-evaluation', activeSku],
    queryFn: () => analyticsService.getEvaluation(activeSku || undefined),
    enabled: !preprocessQuery.isLoading,
    retry: false,
  });

  const reorderQuery = useQuery({
    queryKey: ['analytics-reorder', horizonDays],
    queryFn: () => analyticsService.getReorderRecommendations(horizonDays),
    retry: false,
  });

  const shortageQuery = useQuery({
    queryKey: ['analytics-shortage', horizonDays],
    queryFn: () => analyticsService.getShortageRisk(horizonDays),
    retry: false,
  });

  const overstockQuery = useQuery({
    queryKey: ['analytics-overstock'],
    queryFn: () => analyticsService.getOverstockRisk(90),
    retry: false,
  });

  const anomalyQuery = useQuery({
    queryKey: ['analytics-anomalies'],
    queryFn: () => analyticsService.getAnomalies(),
    retry: false,
  });

  const primaryForecast = forecastQuery.data?.forecasts?.[0];
  const primaryEval = evalQuery.data?.evaluations?.[0];
  const urgentReorders =
    reorderQuery.data?.recommendations.filter((r) => r.priority === 'urgent').length ?? 0;

  const chartData =
    primaryForecast?.daily_forecast.map((pt) => ({
      date: pt.date.slice(5),
      Predicted: pt.predicted_quantity,
      Lower: pt.confidence_lower,
      Upper: pt.confidence_upper,
    })) ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 rounded-xl border border-teal/30 bg-teal/5 p-4 md:flex-row md:items-center md:justify-between">
        <div className="flex items-start gap-3">
          <Info className="mt-0.5 h-5 w-5 shrink-0 text-teal" />
          <div className="space-y-1 text-sm">
            <p className="font-semibold text-foreground">
              AI Demand Forecasting & Supply Risk Intelligence
              {forecastQuery.data?.is_synthetic_dataset ? ' (Synthetic Dataset Mode)' : ''}
            </p>
            <p className="text-muted-foreground">
              {forecastQuery.data?.limitations_note ??
                'Chronological 80/20 split without shuffling prevents data leakage. Models support inventory planning only and do not provide clinical or therapeutic guidance.'}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="text-xs font-medium text-muted-foreground" htmlFor="sku-select">
            SKU:
          </label>
          <select
            id="sku-select"
            value={activeSku}
            onChange={(e) => setSelectedSku(e.target.value)}
            className="rounded-md border border-border bg-card px-2.5 py-1.5 text-sm text-foreground"
          >
            {(preprocessQuery.data?.skus_covered ?? []).map((sku) => (
              <option key={sku} value={sku}>
                {sku}
              </option>
            ))}
          </select>

          <label className="text-xs font-medium text-muted-foreground" htmlFor="horizon-select">
            Horizon:
          </label>
          <select
            id="horizon-select"
            value={horizonDays}
            onChange={(e) => setHorizonDays(Number(e.target.value))}
            className="rounded-md border border-border bg-card px-2.5 py-1.5 text-sm text-foreground"
          >
            <option value={14}>14 days</option>
            <option value={30}>30 days</option>
            <option value={60}>60 days</option>
          </select>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center gap-1.5">
              <BrainCircuit className="h-4 w-4 text-teal" />
              Predicted {horizonDays}d Demand
            </CardDescription>
            <CardTitle className="text-2xl">
              {primaryForecast ? `${primaryForecast.predicted_total_demand.toFixed(1)} units` : '—'}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Holdout RMSE: {primaryForecast?.holdout_rmse ?? '—'} | MAE:{' '}
            {primaryForecast?.holdout_mae ?? '—'}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center gap-1.5">
              <PackageCheck className="h-4 w-4 text-amber-600" />
              Urgent Reorder SKUs
            </CardDescription>
            <CardTitle className="text-2xl text-amber-600">{urgentReorders}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Evaluated SKUs: {reorderQuery.data?.recommendations.length ?? 0}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center gap-1.5">
              <AlertTriangle className="h-4 w-4 text-rose-600" />
              Critical Shortage Risk
            </CardDescription>
            <CardTitle className="text-2xl text-rose-600">
              {shortageQuery.data?.critical_count ?? 0}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Overstock alerts (&gt;90d cover): {overstockQuery.data?.at_risk_count ?? 0}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center gap-1.5">
              <ShieldAlert className="h-4 w-4 text-navy" />
              Statistical Anomalies
            </CardDescription>
            <CardTitle className="text-2xl">{anomalyQuery.data?.anomaly_count ?? 0}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Scanned: {anomalyQuery.data?.evaluated_count ?? 0} ({anomalyQuery.data?.source ?? '—'})
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-teal" />
            XGBoost Demand Forecast & Uncertainty Band ({activeSku || 'All SKUs'})
          </CardTitle>
          <CardDescription>
            Autoregressive daily demand projection with widening 90% confidence interval.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {forecastQuery.isLoading ? (
            <Skeleton className="h-72 w-full" />
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                  <XAxis dataKey="date" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Area
                    type="monotone"
                    dataKey="Upper"
                    fill="#0d9488"
                    fillOpacity={0.14}
                    stroke="#0d9488"
                    strokeOpacity={0.35}
                    name="Upper Bound"
                  />
                  <Area
                    type="monotone"
                    dataKey="Lower"
                    fill="#ffffff"
                    fillOpacity={0.6}
                    stroke="#94a3b8"
                    strokeDasharray="3 3"
                    name="Lower Bound"
                  />
                  <Line
                    type="monotone"
                    dataKey="Predicted"
                    stroke="#0f172a"
                    strokeWidth={2.5}
                    dot={false}
                    name="XGBoost Prediction"
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>

      {primaryEval && (
        <Card>
          <CardHeader>
            <CardTitle>
              Chronological Benchmark: Baseline vs. XGBoost ({primaryEval.medicine_sku})
            </CardTitle>
            <CardDescription>
              Split: {primaryEval.train_samples} train / {primaryEval.test_samples} chronological
              holdout rows ({evalQuery.data?.split_strategy}). Improvement:{' '}
              {primaryEval.rmse_improvement_vs_baseline_pct}% RMSE reduction.
            </CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-border text-xs uppercase text-muted-foreground">
                  <th className="py-2 pr-4">Model</th>
                  <th className="py-2 pr-4">MAE</th>
                  <th className="py-2 pr-4">RMSE</th>
                  <th className="py-2 pr-4">MAPE %</th>
                  <th className="py-2 pr-4">R2</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody>
                <tr className="border-b border-border/60">
                  <td className="py-2.5 pr-4 font-medium">
                    Statistical Baseline (DOW + Trailing Avg)
                  </td>
                  <td className="py-2.5 pr-4">{primaryEval.baseline.mae}</td>
                  <td className="py-2.5 pr-4">{primaryEval.baseline.rmse}</td>
                  <td className="py-2.5 pr-4">{primaryEval.baseline.mape_pct}%</td>
                  <td className="py-2.5 pr-4">{primaryEval.baseline.r2}</td>
                  <td className="py-2.5">
                    {primaryEval.winner === 'baseline' ? (
                      <Badge variant="success">Best Holdout</Badge>
                    ) : (
                      <Badge variant="secondary">Reference</Badge>
                    )}
                  </td>
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-medium">XGBoost Regressor</td>
                  <td className="py-2.5 pr-4">{primaryEval.xgboost.mae}</td>
                  <td className="py-2.5 pr-4">{primaryEval.xgboost.rmse}</td>
                  <td className="py-2.5 pr-4">{primaryEval.xgboost.mape_pct}%</td>
                  <td className="py-2.5 pr-4">{primaryEval.xgboost.r2}</td>
                  <td className="py-2.5">
                    {primaryEval.winner === 'xgboost_regressor' ? (
                      <Badge variant="success">Winner</Badge>
                    ) : (
                      <Badge variant="secondary">Evaluated</Badge>
                    )}
                  </td>
                </tr>
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Dynamic Reorder & Shortage Risks</CardTitle>
            <CardDescription>
              Safety stock & reorder quantities driven by forecasted demand and lead-time cover.
            </CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-border text-xs uppercase text-muted-foreground">
                  <th className="py-2 pr-3">SKU</th>
                  <th className="py-2 pr-3">Available</th>
                  <th className="py-2 pr-3">Reorder Point</th>
                  <th className="py-2 pr-3">Suggested Order</th>
                  <th className="py-2">Priority</th>
                </tr>
              </thead>
              <tbody>
                {(reorderQuery.data?.recommendations ?? []).slice(0, 8).map((rec) => (
                  <tr key={rec.medicine_sku} className="border-b border-border/60">
                    <td className="py-2 pr-3 font-medium">
                      <div>{rec.medicine_sku}</div>
                      <div className="text-xs text-muted-foreground">{rec.medicine_name}</div>
                    </td>
                    <td className="py-2 pr-3">{rec.current_available}</td>
                    <td className="py-2 pr-3">{rec.reorder_point}</td>
                    <td className="py-2 pr-3 font-semibold">{rec.recommended_reorder_quantity}</td>
                    <td className="py-2">
                      <Badge
                        variant={
                          rec.priority === 'urgent'
                            ? 'danger'
                            : rec.priority === 'recommended'
                              ? 'warning'
                              : 'success'
                        }
                      >
                        {rec.priority}
                      </Badge>
                    </td>
                  </tr>
                ))}
                {(reorderQuery.data?.recommendations ?? []).length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-4 text-center text-muted-foreground">
                      No active SKUs in catalog yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Detected Inventory Anomalies</CardTitle>
            <CardDescription>
              Outliers flagged via Modified Z-score (MAD) and IsolationForest.
            </CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-border text-xs uppercase text-muted-foreground">
                  <th className="py-2 pr-3">Reference</th>
                  <th className="py-2 pr-3">SKU</th>
                  <th className="py-2 pr-3">Delta</th>
                  <th className="py-2 pr-3">Mod Z</th>
                  <th className="py-2">Severity</th>
                </tr>
              </thead>
              <tbody>
                {(anomalyQuery.data?.anomalies ?? []).slice(0, 8).map((anom) => (
                  <tr
                    key={`${anom.reference}-${anom.timestamp}`}
                    className="border-b border-border/60"
                  >
                    <td className="py-2 pr-3 font-mono text-xs">{anom.reference}</td>
                    <td className="py-2 pr-3">{anom.medicine_sku}</td>
                    <td className="py-2 pr-3 font-semibold">{anom.quantity_delta}</td>
                    <td className="py-2 pr-3">{anom.modified_z_score}</td>
                    <td className="py-2">
                      <Badge variant={anom.severity === 'critical' ? 'danger' : 'warning'}>
                        {anom.severity}
                      </Badge>
                    </td>
                  </tr>
                ))}
                {(anomalyQuery.data?.anomalies ?? []).length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-4 text-center text-muted-foreground">
                      No abnormal spikes detected across recent transactions.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
