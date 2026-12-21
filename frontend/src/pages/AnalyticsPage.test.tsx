import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { analyticsService } from '@/services/analyticsService';
import { batchesService } from '@/services/batchesService';
import { inventoryService } from '@/services/inventoryService';

import { AnalyticsPage } from './AnalyticsPage';
import { QualityPage } from './QualityPage';

afterEach(() => {
  vi.restoreAllMocks();
});

describe('AI Analytics & Cold-Chain Quality Pages', () => {
  it('renders XGBoost forecast, baseline comparison, reorder recommendations, and anomalies', async () => {
    vi.spyOn(analyticsService, 'getPreprocessSummary').mockResolvedValue({
      is_synthetic_dataset: true,
      dataset_path: 'synthetic_pharma_demand.csv',
      raw_rows: 360,
      processed_rows: 360,
      train_rows: 288,
      test_rows: 72,
      train_date_range: ['2026-01-01', '2026-10-15'],
      test_date_range: ['2026-10-16', '2026-12-26'],
      feature_columns: ['lag_1', 'lag_7'],
      skus_covered: ['MED-001'],
    });
    vi.spyOn(analyticsService, 'getXgboostForecast').mockResolvedValue({
      is_synthetic_dataset: true,
      limitations_note: 'Synthetic evaluation only; not clinically validated.',
      forecasts: [
        {
          model_name: 'xgboost_regressor',
          medicine_sku: 'MED-001',
          horizon_days: 30,
          predicted_daily_avg: 42.5,
          predicted_total_demand: 1275.0,
          holdout_mae: 3.1,
          holdout_rmse: 4.2,
          top_features: { lag_7: 0.45 },
          daily_forecast: [
            {
              date: '2026-12-27',
              predicted_quantity: 42.5,
              confidence_lower: 35.0,
              confidence_upper: 50.0,
            },
          ],
        },
      ],
    });
    vi.spyOn(analyticsService, 'getEvaluation').mockResolvedValue({
      is_synthetic_dataset: true,
      split_strategy: 'chronological_80_20_no_shuffle',
      disclaimer: 'Not clinically validated.',
      evaluations: [
        {
          medicine_sku: 'MED-001',
          train_samples: 288,
          test_samples: 72,
          train_end_date: '2026-10-15',
          test_start_date: '2026-10-16',
          baseline: { mae: 6.4, rmse: 7.8, mape_pct: 14.2, r2: 0.41 },
          xgboost: { mae: 3.1, rmse: 4.2, mape_pct: 7.8, r2: 0.84 },
          winner: 'xgboost_regressor',
          rmse_improvement_vs_baseline_pct: 46.15,
        },
      ],
    });
    vi.spyOn(analyticsService, 'getReorderRecommendations').mockResolvedValueOnce({
      is_synthetic_dataset: true,
      horizon_days: 30,
      recommendations: [
        {
          medicine_sku: 'MED-001',
          medicine_name: 'Amoxicillin 500mg',
          current_available: 120,
          on_order_quantity: 0,
          predicted_daily_avg: 42.5,
          lead_time_days: 7,
          safety_stock: 19,
          reorder_point: 317,
          recommended_reorder_quantity: 1174,
          priority: 'urgent',
        },
      ],
    });
    vi.spyOn(analyticsService, 'getShortageRisk').mockResolvedValueOnce({
      is_synthetic_dataset: true,
      horizon_days: 30,
      critical_count: 1,
      shortage_predictions: [],
    });
    vi.spyOn(analyticsService, 'getOverstockRisk').mockResolvedValueOnce({
      is_synthetic_dataset: true,
      max_cover_days: 90,
      at_risk_count: 0,
      overstock_risks: [],
    });
    vi.spyOn(analyticsService, 'getAnomalies').mockResolvedValueOnce({
      method: 'modified_zscore_mad_and_isolation_forest',
      source: 'live_stock_transactions',
      evaluated_count: 18,
      anomaly_count: 1,
      anomalies: [
        {
          reference: 'ADJ-999',
          medicine_sku: 'MED-001',
          warehouse_code: 'WH-01',
          transaction_type: 'adjustment',
          quantity_delta: 450,
          modified_z_score: 5.2,
          isolation_score: 0.72,
          severity: 'critical',
          timestamp: '2026-12-20T09:00:00Z',
        },
      ],
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <AnalyticsPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('1275.0 units')).toBeInTheDocument();
      expect(screen.getByText('Amoxicillin 500mg')).toBeInTheDocument();
      expect(screen.getByText('ADJ-999')).toBeInTheDocument();
      expect(screen.getByText(/46.15% RMSE reduction/i)).toBeInTheDocument();
    });
  });

  it('renders cold-chain compliance metrics and excursion log on QualityPage', async () => {
    vi.spyOn(analyticsService, 'getTemperatureSummary').mockResolvedValueOnce({
      total_readings: 4,
      excursion_count: 1,
      compliance_rate_pct: 75.0,
    });
    vi.spyOn(analyticsService, 'listTemperatureLogs').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 't-1',
          warehouse: 'wh-1',
          warehouse_code: 'WH-COLD',
          location: null,
          location_code: '',
          sensor_id: 'SNS-FRIDGE-01',
          temperature_celsius: '11.40',
          humidity_pct: '45.00',
          min_threshold_c: '2.00',
          max_threshold_c: '8.00',
          is_excursion: true,
          recorded_at: '2026-12-21T10:00:00Z',
          notes: 'Compressor spike',
          created_at: '2026-12-21T10:00:00Z',
        },
      ],
    });
    vi.spyOn(inventoryService, 'listWarehouses').mockResolvedValueOnce({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'wh-1',
          code: 'WH-COLD',
          name: 'Cold Vault',
          address: '100 Main St',
          city: 'Boston',
          state: 'MA',
          country: 'USA',
          manager_name: 'Alice',
          supports_cold_chain: true,
          capacity_units: 5000,
          is_active: true,
          location_count: 2,
        },
      ],
    });
    vi.spyOn(batchesService, 'listRecalls').mockResolvedValueOnce({
      count: 0,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [],
    });
    vi.spyOn(batchesService, 'listDamagedStock').mockResolvedValueOnce({
      count: 0,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [],
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <QualityPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('75%')).toBeInTheDocument();
      expect(screen.getByText('SNS-FRIDGE-01')).toBeInTheDocument();
      expect(screen.getByText('EXCURSION')).toBeInTheDocument();
    });
  });
});
