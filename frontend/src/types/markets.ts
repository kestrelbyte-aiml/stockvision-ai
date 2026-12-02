export type ExchangeCode = "NSE" | "BSE" | "NASDAQ" | "NYSE" | "FOREX";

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
  last_price: number;
  previous_close: number;
  change: number;
  change_percent: number;
  day_high: number | null;
  day_low: number | null;
  day_open: number | null;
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
