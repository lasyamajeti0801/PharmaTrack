import { apiClient } from '@/lib/apiClient';
import type { PaginatedResponse } from '@/types/api';

export interface PreprocessingSummary {
  is_synthetic_dataset: boolean;
  dataset_path: string;
  raw_rows: number;
  processed_rows: number;
  train_rows: number;
  test_rows: number;
  train_date_range: [string, string];
  test_date_range: [string, string];
  feature_columns: string[];
  skus_covered: string[];
}

export interface DailyForecastPoint {
  date: string;
  predicted_quantity: number;
  confidence_lower: number;
  confidence_upper: number;
}

export interface XgboostSkuForecast {
  model_name: string;
  medicine_sku: string;
  horizon_days: number;
  predicted_daily_avg: number;
  predicted_total_demand: number;
  holdout_mae: number;
  holdout_rmse: number;
  top_features: Record<string, number>;
  daily_forecast: DailyForecastPoint[];
}

export interface ForecastEvaluationEntry {
  medicine_sku: string;
  train_samples: number;
  test_samples: number;
  train_end_date: string;
  test_start_date: string;
  baseline: { mae: number; rmse: number; mape_pct: number; r2: number };
  xgboost: { mae: number; rmse: number; mape_pct: number; r2: number };
  winner: string;
  rmse_improvement_vs_baseline_pct: number;
}

export interface ReorderRecommendation {
  medicine_sku: string;
  medicine_name: string;
  current_available: number;
  on_order_quantity: number;
  predicted_daily_avg: number;
  lead_time_days: number;
  safety_stock: number;
  reorder_point: number;
  recommended_reorder_quantity: number;
  priority: 'urgent' | 'recommended' | 'healthy';
}

export interface ShortagePrediction {
  medicine_sku: string;
  medicine_name: string;
  current_available: number;
  on_order_quantity: number;
  predicted_daily_avg: number;
  days_of_cover: number;
  effective_days_of_cover: number;
  projected_stockout_date: string;
  shortfall_units: number;
  risk_level: 'critical' | 'high' | 'moderate' | 'low';
}

export interface OverstockRisk {
  medicine_sku: string;
  medicine_name: string;
  current_available: number;
  days_of_cover: number;
  max_recommended_units: number;
  excess_units: number;
  excess_value: number;
  expiry_at_risk_units: number;
  risk_level: string;
}

export interface InventoryAnomaly {
  reference: string;
  medicine_sku: string;
  warehouse_code: string;
  transaction_type: string;
  quantity_delta: number;
  modified_z_score: number;
  isolation_score: number;
  severity: 'critical' | 'warning';
  timestamp: string;
}

export interface TemperatureLog {
  id: string;
  warehouse: string;
  warehouse_code: string;
  location: string | null;
  location_code: string;
  sensor_id: string;
  temperature_celsius: string;
  humidity_pct: string | null;
  min_threshold_c: string;
  max_threshold_c: string;
  is_excursion: boolean;
  recorded_at: string;
  notes: string;
  created_at: string;
}

export interface TemperatureSummary {
  total_readings: number;
  excursion_count: number;
  compliance_rate_pct: number;
}

export const analyticsService = {
  async getPreprocessSummary() {
    const { data } = await apiClient.get<{ success: boolean; data: PreprocessingSummary }>(
      '/analytics/preprocess/',
    );
    return data.data;
  },

  async getXgboostForecast(sku?: string, horizonDays = 30) {
    const { data } = await apiClient.get<{
      success: boolean;
      data: {
        is_synthetic_dataset: boolean;
        limitations_note: string;
        forecasts: XgboostSkuForecast[];
      };
    }>('/analytics/xgboost-forecast/', {
      params: { sku: sku || undefined, horizon_days: horizonDays },
    });
    return data.data;
  },

  async getEvaluation(sku?: string) {
    const { data } = await apiClient.get<{
      success: boolean;
      data: {
        is_synthetic_dataset: boolean;
        split_strategy: string;
        disclaimer: string;
        evaluations: ForecastEvaluationEntry[];
      };
    }>('/analytics/evaluation/', { params: { sku: sku || undefined } });
    return data.data;
  },

  async getReorderRecommendations(horizonDays = 30) {
    const { data } = await apiClient.get<{
      success: boolean;
      data: {
        is_synthetic_dataset: boolean;
        horizon_days: number;
        recommendations: ReorderRecommendation[];
      };
    }>('/analytics/reorder-recommendations/', { params: { horizon_days: horizonDays } });
    return data.data;
  },

  async getShortageRisk(horizonDays = 30) {
    const { data } = await apiClient.get<{
      success: boolean;
      data: {
        is_synthetic_dataset: boolean;
        horizon_days: number;
        critical_count: number;
        shortage_predictions: ShortagePrediction[];
      };
    }>('/analytics/shortage-risk/', { params: { horizon_days: horizonDays } });
    return data.data;
  },

  async getOverstockRisk(maxCoverDays = 90) {
    const { data } = await apiClient.get<{
      success: boolean;
      data: {
        is_synthetic_dataset: boolean;
        max_cover_days: number;
        at_risk_count: number;
        overstock_risks: OverstockRisk[];
      };
    }>('/analytics/overstock-risk/', { params: { max_cover_days: maxCoverDays } });
    return data.data;
  },

  async getAnomalies() {
    const { data } = await apiClient.get<{
      success: boolean;
      data: {
        method: string;
        source: string;
        evaluated_count: number;
        anomaly_count: number;
        anomalies: InventoryAnomaly[];
      };
    }>('/analytics/anomalies/');
    return data.data;
  },

  async listTemperatureLogs(params?: Record<string, string | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<TemperatureLog>>('/temperature-logs/', {
      params,
    });
    return data;
  },

  async getTemperatureSummary() {
    const { data } = await apiClient.get<{ success: boolean; data: TemperatureSummary }>(
      '/temperature-logs/summary/',
    );
    return data.data;
  },

  async recordTemperature(payload: {
    warehouse: string;
    sensor_id: string;
    temperature_celsius: string;
    humidity_pct?: string;
    notes?: string;
  }) {
    const { data } = await apiClient.post<TemperatureLog>('/temperature-logs/', payload);
    return data;
  },
};
