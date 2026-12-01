import type { ExchangeCode } from "./markets";

export type ForecastModelType = "LSTM" | "RANDOM_FOREST" | "XGBOOST";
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
  metrics: ForecastMetrics;
  predictions: ForecastPoint[];
  backtest_series: BacktestPoint[];
  feature_importances: FeatureImportanceItem[];
  projected_end_price: number;
  projected_change_pct: number;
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
