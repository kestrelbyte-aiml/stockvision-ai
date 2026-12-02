export type ExchangeCode =
  | "NSE"
  | "BSE"
  | "NASDAQ"
  | "NYSE"
  | "FOREX"
  | "INDEX"
  | "CRYPTO";

export interface InstrumentSearchResult {
  symbol: string;
  exchange: ExchangeCode;
  provider_symbol: string;
  name: string;
  sector: string | null;
  currency: string;
  market_region: string;
}

export interface MarketQuote {
  symbol: string;
  exchange: ExchangeCode;
  provider_symbol: string;
  name: string;
  currency: string;
  sector?: string | null;
  market_region?: string | null;
  last_price: number;
  previous_close: number;
  change: number;
  change_percent: number;
  day_high: number | null;
  day_low: number | null;
  day_open: number | null;
  fifty_two_week_high?: number | null;
  fifty_two_week_low?: number | null;
  market_cap?: number | null;
  volume: number | null;
  as_of_utc: string;
  market_status: string;
  source: string;
  feed_type: string;
  is_delayed: boolean;
}

export interface CandleBar {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface IndicatorPoint {
  time: number;
  value: number | null;
}

export interface MacdPoint {
  time: number;
  macd: number | null;
  signal: number | null;
  histogram: number | null;
}

export interface BollingerPoint {
  time: number;
  upper: number | null;
  middle: number | null;
  lower: number | null;
}

export interface IndicatorBundle {
  sma20: IndicatorPoint[];
  sma50: IndicatorPoint[];
  ema12: IndicatorPoint[];
  ema26: IndicatorPoint[];
  vwap: IndicatorPoint[];
  rsi14: IndicatorPoint[];
  atr14: IndicatorPoint[];
  macd: MacdPoint[];
  bollinger: BollingerPoint[];
}

export interface HistoricalMarketData {
  symbol: string;
  exchange: ExchangeCode;
  provider_symbol: string;
  name: string;
  currency: string;
  interval: string;
  period: string;
  market_status: string;
  source: string;
  feed_type: string;
  is_delayed: boolean;
  as_of_utc: string;
  candles: CandleBar[];
  indicators: IndicatorBundle;
}

export interface FundamentalProfile {
  available: boolean;
  source: string;
  unavailable_reason: string | null;
  long_business_summary: string | null;
  sector: string | null;
  industry: string | null;
  website: string | null;
  country: string | null;
  employees: number | null;
  market_cap: number | null;
  trailing_pe: number | null;
  forward_pe: number | null;
  price_to_book: number | null;
  dividend_yield: number | null;
  beta: number | null;
  roe: number | null;
  profit_margin: number | null;
  operating_margin: number | null;
  revenue_growth: number | null;
  earnings_growth: number | null;
  debt_to_equity: number | null;
  current_ratio: number | null;
  free_cash_flow: number | null;
  target_mean_price: number | null;
  recommendation_key: string | null;
}

export interface FinancialPeriodRow {
  period_end: string;
  total_revenue: number | null;
  gross_profit: number | null;
  operating_income: number | null;
  net_income: number | null;
  total_assets: number | null;
  total_debt: number | null;
}

export interface UnusualVolumeItem {
  symbol: string;
  exchange: ExchangeCode;
  name: string;
  currency: string;
  last_price: number;
  change_percent: number;
  volume: number;
  avg_volume_20d: number;
  volume_ratio: number;
}

export interface SectorPerformanceItem {
  sector: string;
  stock_count: number;
  avg_change_pct: number;
  avg_5d_return_pct: number | null;
  avg_20d_return_pct: number | null;
  leader_symbol: string;
  leader_change_pct: number;
}

export interface HeatmapTile {
  symbol: string;
  exchange: ExchangeCode;
  name: string;
  sector: string;
  region: string;
  currency: string;
  last_price: number;
  change_percent: number;
  volume: number | null;
}

export interface EarningsEventItem {
  symbol: string;
  exchange: ExchangeCode;
  name: string;
  earnings_date: string;
  eps_estimate: number | null;
  source: string;
}

export interface InstitutionalFeedBlock {
  available: boolean;
  status: string;
  source: string;
  message: string;
  items: Record<string, unknown>[];
}

export interface AdvancedDashboardData {
  as_of_utc: string;
  source: string;
  is_delayed: boolean;
  indices: MarketQuote[];
  crypto: MarketQuote[];
  top_gainers: MarketQuote[];
  top_losers: MarketQuote[];
  most_active: MarketQuote[];
  unusual_volume: UnusualVolumeItem[];
  sectors: SectorPerformanceItem[];
  heatmap: HeatmapTile[];
  earnings_calendar: EarningsEventItem[];
  ipo_centre: InstitutionalFeedBlock;
  fii_dii_activity: InstitutionalFeedBlock;
}

export interface StockComparisonItem {
  quote: MarketQuote;
  fundamentals: FundamentalProfile;
  normalized_series: IndicatorPoint[];
  return_1m_pct: number | null;
  return_3m_pct: number | null;
  annualized_volatility_pct: number | null;
}

export interface StockComparisonResponse {
  period: string;
  items: StockComparisonItem[];
}

export interface StockDetailResponse {
  quote: MarketQuote;
  history: HistoricalMarketData;
  fundamentals: FundamentalProfile;
  financials: FinancialPeriodRow[];
  recent_news: Record<string, unknown>[];
  forecast_history: Record<string, unknown>[];
  risk_summary: Record<string, unknown>;
  stock_dna: StockDnaResponse | null;
}

export interface StockDnaResponse {
  symbol: string;
  exchange: string;
  as_of_utc: string;
  dna_scores: {
    momentum_score: number;
    volatility_risk_score: number;
    growth_score: number | null;
    financial_health_score: number | null;
    risk_classification: string;
  };
  historical_behavior: {
    return_1m_pct: number;
    return_3m_pct: number;
    annualized_volatility_pct: number;
    max_drawdown_1y_pct: number;
    benchmark_symbol: string;
    benchmark_correlation: number | null;
    estimated_beta: number | null;
  };
  methodology: Record<string, string>;
  xai_drivers: {
    factor: string;
    raw_value: string;
    impact: "BULLISH" | "BEARISH" | "NEUTRAL";
    contribution_score: number;
    explanation: string;
  }[];
  fundamentals_available: boolean;
}
