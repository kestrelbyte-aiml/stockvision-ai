import type { ExchangeCode, MarketQuote } from "./markets";

export interface WatchlistItem {
  id: string;
  watchlist_id: string;
  instrument_id: string;
  symbol: string;
  exchange: ExchangeCode;
  provider_symbol: string;
  name: string;
  sector: string | null;
  currency: string;
  sort_order: number;
  quote: MarketQuote | null;
  quote_error: string | null;
}

export interface Watchlist {
  id: string;
  user_id: string;
  name: string;
  created_at: string;
  items: WatchlistItem[];
}

export interface ScreenerItem {
  symbol: string;
  exchange: ExchangeCode;
  provider_symbol: string;
  name: string;
  sector: string | null;
  currency: string;
  market_region: string;
  last_price: number;
  change_percent: number;
  volume: number | null;
  rsi14: number | null;
  sma20: number | null;
  sma50: number | null;
  macd_histogram: number | null;
  trend_bias: "BULLISH" | "NEUTRAL" | "BEARISH";
  source: string;
  feed_type: string;
  as_of_utc: string;
}

export interface ScreenerResponse {
  total_scanned: number;
  matched_count: number;
  unavailable_count: number;
  source: string;
  feed_type: string;
  items: ScreenerItem[];
}

export type SentimentLabel = "BULLISH" | "NEUTRAL" | "BEARISH";

export interface NewsArticle {
  id: string;
  symbol: string | null;
  headline: string;
  source: string;
  url: string;
  published_at: string;
  sentiment_label: SentimentLabel;
  sentiment_score: number;
}

export interface SentimentSummary {
  query: string;
  total_articles: number;
  bullish_count: number;
  neutral_count: number;
  bearish_count: number;
  average_score: number;
  overall_bias: SentimentLabel;
  articles: NewsArticle[];
}
