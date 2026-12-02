import axios from "axios";
import type {
  AccountSwitchResponse,
  AuthSession,
  LedgerTransaction,
  TradingAccount,
} from "../types/auth";
import type { HealthResponse, SystemInfoResponse } from "../types/system";
import type {
  BrokerProviderCode,
  BrokerProviderInfo,
  BrokerStatusResponse,
  LiveOrderExecutionResponse,
  LiveOrderPreviewResponse,
} from "../types/broker";
import type {
  ForecastComparisonResponse,
  ModelSelection,
  SavedForecastRunSummary,
} from "../types/forecasting";
import type { ForumCategory, ForumPost } from "../types/forums";
import type {
  ExchangeCode,
  HistoricalMarketData,
  InstrumentSearchResult,
  MarketQuote,
} from "../types/markets";
import type {
  ScreenerResponse,
  SentimentSummary,
  Watchlist,
} from "../types/phase4";
import type {
  OrderExecutionResponse,
  OrderItem,
  OrderSide,
  OrderType,
  PortfolioSummary,
  RiskRule,
  TradeFill,
} from "../types/trading";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api/v1";
export const AUTH_TOKEN_STORAGE_KEY = "stockvision_access_token";
export const AUTH_UNAUTHORIZED_EVENT = "stockvision:unauthorized";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (
      axios.isAxiosError(error) &&
      error.response?.status === 401 &&
      !error.config?.url?.includes("/auth/login") &&
      !error.config?.url?.includes("/auth/register")
    ) {
      localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
      window.dispatchEvent(new Event(AUTH_UNAUTHORIZED_EVENT));
    }
    return Promise.reject(error);
  }
);

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>("/health");
  return data;
}

export async function fetchSystemInfo(): Promise<SystemInfoResponse> {
  const { data } = await apiClient.get<SystemInfoResponse>("/system/info");
  return data;
}

export async function registerUser(payload: {
  email: string;
  full_name: string;
  password: string;
  preferred_currency: "INR" | "USD";
}): Promise<AuthSession> {
  const { data } = await apiClient.post<AuthSession>("/auth/register", payload);
  return data;
}

export async function loginUser(payload: {
  email: string;
  password: string;
}): Promise<AuthSession> {
  const { data } = await apiClient.post<AuthSession>("/auth/login", payload);
  return data;
}

export async function fetchCurrentSession(): Promise<AuthSession> {
  const { data } = await apiClient.get<AuthSession>("/auth/me");
  return data;
}

export async function fetchUserAccounts(): Promise<TradingAccount[]> {
  const { data } = await apiClient.get<TradingAccount[]>("/accounts");
  return data;
}

export async function switchActiveAccount(
  accountId: string
): Promise<AccountSwitchResponse> {
  const { data } = await apiClient.post<AccountSwitchResponse>(
    `/accounts/${accountId}/select`
  );
  return data;
}

export async function fetchAccountLedger(
  accountId: string
): Promise<LedgerTransaction[]> {
  const { data } = await apiClient.get<LedgerTransaction[]>(
    `/accounts/${accountId}/ledger`
  );
  return data;
}

export async function searchMarketInstruments(
  q: string,
  exchange?: ExchangeCode
): Promise<InstrumentSearchResult[]> {
  const { data } = await apiClient.get<InstrumentSearchResult[]>(
    "/markets/search",
    { params: { q, ...(exchange ? { exchange } : {}) } }
  );
  return data;
}

export async function fetchMarketQuote(
  symbol: string,
  exchange: ExchangeCode
): Promise<MarketQuote> {
  const { data } = await apiClient.get<MarketQuote>("/markets/quote", {
    params: { symbol, exchange },
  });
  return data;
}

export async function fetchMarketHistory(params: {
  symbol: string;
  exchange: ExchangeCode;
  interval: string;
  period: string;
  indicators?: string;
}): Promise<HistoricalMarketData> {
  const { data } = await apiClient.get<HistoricalMarketData>(
    "/markets/history",
    { params }
  );
  return data;
}

export async function fetchWatchlists(
  includeQuotes = true
): Promise<Watchlist[]> {
  const { data } = await apiClient.get<Watchlist[]>("/watchlists", {
    params: { include_quotes: includeQuotes },
  });
  return data;
}

export async function createWatchlist(name: string): Promise<Watchlist> {
  const { data } = await apiClient.post<Watchlist>("/watchlists", { name });
  return data;
}

export async function addWatchlistItem(
  watchlistId: string,
  symbol: string,
  exchange: ExchangeCode
): Promise<Watchlist> {
  const { data } = await apiClient.post<Watchlist>(
    `/watchlists/${watchlistId}/items`,
    { symbol, exchange }
  );
  return data;
}

export async function removeWatchlistItem(
  watchlistId: string,
  itemId: string
): Promise<Watchlist> {
  const { data } = await apiClient.delete<Watchlist>(
    `/watchlists/${watchlistId}/items/${itemId}`
  );
  return data;
}

export async function runStockScreener(params: {
  region?: string;
  exchange?: ExchangeCode;
  min_rsi?: number;
  max_rsi?: number;
  trend?: string;
}): Promise<ScreenerResponse> {
  const { data } = await apiClient.get<ScreenerResponse>("/screener", {
    params,
  });
  return data;
}

export async function fetchNewsSentiment(params: {
  symbol?: string;
  exchange?: ExchangeCode;
  query?: string;
  limit?: number;
}): Promise<SentimentSummary> {
  const { data } = await apiClient.get<SentimentSummary>("/news", { params });
  return data;
}

export async function placeDemoOrder(payload: {
  symbol: string;
  exchange: ExchangeCode;
  side: OrderSide;
  order_type: OrderType;
  quantity: number;
  limit_price?: number;
  stop_price?: number;
}): Promise<OrderExecutionResponse> {
  const { data } = await apiClient.post<OrderExecutionResponse>(
    "/trading/orders",
    payload
  );
  return data;
}

export async function fetchOrders(): Promise<OrderItem[]> {
  const { data } = await apiClient.get<OrderItem[]>("/trading/orders");
  return data;
}

export async function evaluatePendingOrders(): Promise<OrderItem[]> {
  const { data } = await apiClient.post<OrderItem[]>(
    "/trading/orders/evaluate"
  );
  return data;
}

export async function cancelPendingOrder(orderId: string): Promise<OrderItem> {
  const { data } = await apiClient.post<OrderItem>(
    `/trading/orders/${orderId}/cancel`
  );
  return data;
}

export async function fetchTrades(): Promise<TradeFill[]> {
  const { data } = await apiClient.get<TradeFill[]>("/trading/trades");
  return data;
}

export async function fetchPortfolio(): Promise<PortfolioSummary> {
  const { data } = await apiClient.get<PortfolioSummary>("/trading/portfolio");
  return data;
}

export async function resetDemoAccount(): Promise<TradingAccount> {
  const { data } = await apiClient.post<TradingAccount>("/trading/demo/reset");
  return data;
}

export async function fetchRiskRules(): Promise<RiskRule> {
  const { data } = await apiClient.get<RiskRule>("/risk/rules");
  return data;
}

export async function updateRiskRules(payload: {
  max_position_pct?: number;
  max_daily_loss?: number;
  max_open_orders?: number;
  require_stop_loss?: boolean;
  kill_switch_active?: boolean;
}): Promise<RiskRule> {
  const { data } = await apiClient.put<RiskRule>("/risk/rules", payload);
  return data;
}

export async function runAiForecast(payload: {
  symbol: string;
  exchange: ExchangeCode;
  model_selection: ModelSelection;
  horizon_days: number;
}): Promise<ForecastComparisonResponse> {
  const { data } = await apiClient.post<ForecastComparisonResponse>(
    "/ai/forecast",
    payload,
    { timeout: 60000 }
  );
  return data;
}

export async function fetchForecastHistory(params?: {
  symbol?: string;
  exchange?: ExchangeCode;
}): Promise<SavedForecastRunSummary[]> {
  const { data } = await apiClient.get<SavedForecastRunSummary[]>(
    "/ai/history",
    { params }
  );
  return data;
}

export async function fetchBrokerProviders(): Promise<BrokerProviderInfo[]> {
  const { data } = await apiClient.get<BrokerProviderInfo[]>(
    "/broker/providers"
  );
  return data;
}

export async function fetchBrokerStatus(): Promise<BrokerStatusResponse> {
  const { data } = await apiClient.get<BrokerStatusResponse>("/broker/status");
  return data;
}

export async function connectBroker(payload: {
  provider: BrokerProviderCode;
  api_key?: string;
  api_secret?: string;
  access_token?: string;
  use_paper_endpoint?: boolean;
}): Promise<BrokerStatusResponse> {
  const { data } = await apiClient.post<BrokerStatusResponse>(
    "/broker/connect",
    payload
  );
  return data;
}

export async function syncBrokerBalance(): Promise<BrokerStatusResponse> {
  const { data } = await apiClient.post<BrokerStatusResponse>("/broker/sync");
  return data;
}

export async function disconnectBroker(): Promise<BrokerStatusResponse> {
  const { data } = await apiClient.delete<BrokerStatusResponse>(
    "/broker/connection"
  );
  return data;
}

export async function previewLiveOrder(payload: {
  symbol: string;
  exchange: ExchangeCode;
  side: OrderSide;
  order_type: OrderType;
  quantity: number;
  limit_price?: number;
  stop_price?: number;
}): Promise<LiveOrderPreviewResponse> {
  const { data } = await apiClient.post<LiveOrderPreviewResponse>(
    "/broker/orders/preview",
    payload
  );
  return data;
}

export async function executeLiveOrder(payload: {
  confirmation_token: string;
  confirm_real_capital: boolean;
}): Promise<LiveOrderExecutionResponse> {
  const { data } = await apiClient.post<LiveOrderExecutionResponse>(
    "/broker/orders/execute",
    payload
  );
  return data;
}

export async function fetchTickerTape(): Promise<MarketQuote[]> {
  const { data } = await apiClient.get<MarketQuote[]>("/markets/ticker-tape");
  return data;
}

export async function fetchForumPosts(params?: {
  category?: string;
  symbol?: string;
  q?: string;
}): Promise<ForumPost[]> {
  const { data } = await apiClient.get<ForumPost[]>("/forums/posts", {
    params,
  });
  return data;
}

export async function createForumPost(payload: {
  title: string;
  content: string;
  category: ForumCategory;
  symbol?: string;
  exchange?: ExchangeCode;
  sentiment_bias: "BULLISH" | "NEUTRAL" | "BEARISH";
}): Promise<ForumPost> {
  const { data } = await apiClient.post<ForumPost>("/forums/posts", payload);
  return data;
}

export async function createForumComment(
  postId: string,
  content: string
): Promise<ForumPost> {
  const { data } = await apiClient.post<ForumPost>(
    `/forums/posts/${postId}/comments`,
    { content }
  );
  return data;
}

export async function toggleForumLike(postId: string): Promise<ForumPost> {
  const { data } = await apiClient.post<ForumPost>(
    `/forums/posts/${postId}/like`
  );
  return data;
}

export async function deleteForumPost(postId: string): Promise<void> {
  await apiClient.delete(`/forums/posts/${postId}`);
}
