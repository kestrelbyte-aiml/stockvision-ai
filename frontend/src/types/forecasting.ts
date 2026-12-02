import type { ExchangeCode } from "./markets";

export type ForecastModelType = "LSTM" | "RANDOM_FOREST" | "XGBOOST" | "ARIMA";
export type ModelSelection = "ALL" | ForecastModelType;

export interface ForecastPoint {
  step: number;
  time: number;
  date_str: string;
  predicted_price: number;
  lower_bound: number;
  upper_bound: number;
}

export interface BacktestPoint {
  time: number;
  actual_price: number;
  predicted_price: number;
}

export interface FeatureImportanceItem {
  feature: string;
  importance: number;
}

export interface ForecastMetrics {
  rmse: number;
  mae: number;
  mape: number;
  directional_accuracy: number;
  train_samples: number;
  test_samples: number;
}

export interface ModelForecastResult {
  run_id: string;
  model_type: ForecastModelType;
  model_version?: string;
  metrics: ForecastMetrics;
  predictions: ForecastPoint[];
  backtest_series: BacktestPoint[];
  feature_importances: FeatureImportanceItem[];
  projected_end_price: number;
  projected_change_pct: number;
  bullish_probability?: number;
  bearish_probability?: number;
  volatility_estimate?: number;
  training_period_start?: string | null;
  testing_period_end?: string | null;
  signal_bias: "BULLISH" | "NEUTRAL" | "BEARISH";
}

export interface RecentCandle {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface ForecastComparisonResponse {
  symbol: string;
  exchange: ExchangeCode;
  provider_symbol: string;
  currency: string;
  last_close: number;
  last_bar_time: number;
  horizon_days: number;
  source: string;
  feed_type: string;
  disclaimer: string;
  recent_history: RecentCandle[];
  models: ModelForecastResult[];
}

export interface SavedForecastRunSummary {
  id: string;
  symbol: string;
  exchange: ExchangeCode;
  timeframe: string;
  horizon_days: number;
  model_type: ForecastModelType;
  metrics: ForecastMetrics;
  created_at: string;
}

export interface ForecastEvaluationItem {
  id: string;
  forecast_run_id: string;
  symbol: string;
  exchange: string;
  model_type: string;
  model_version: string;
  horizon_days: number;
  forecast_timestamp: string;
  target_date: string;
  reference_price: number;
  predicted_price: number;
  lower_bound: number;
  upper_bound: number;
  actual_price: number | null;
  abs_error: number | null;
  pct_error: number | null;
  direction_correct: boolean | null;
  status: string;
  evaluated_at: string | null;
}

export interface ModelLeaderboardRow {
  model_type: string;
  total_runs: number;
  evaluated_runs: number;
  pending_runs: number;
  avg_mae: number | null;
  avg_rmse: number | null;
  avg_mape: number | null;
  avg_directional_accuracy: number | null;
  realized_hit_rate_pct: number | null;
}

export interface BestModelBySlice {
  slice_key: string;
  best_model: string;
  avg_mape: number;
  directional_accuracy: number;
  run_count: number;
}

export interface PredictionAccountabilityResponse {
  leaderboard: ModelLeaderboardRow[];
  best_by_stock: BestModelBySlice[];
  best_by_horizon: BestModelBySlice[];
  evaluations: ForecastEvaluationItem[];
}
