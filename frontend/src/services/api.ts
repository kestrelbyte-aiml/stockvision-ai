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
  PredictionAccountabilityResponse,
  SavedForecastRunSummary,
} from "../types/forecasting";
import type { ForumCategory, ForumPost } from "../types/forums";
import type {
  AdvancedDashboardData,
  ExchangeCode,
  HistoricalMarketData,
  InstrumentSearchResult,
  MarketQuote,
  StockComparisonResponse,
  StockDetailResponse,
  StockDnaResponse,
} from "../types/markets";
import type {
  AssistantQueryResponse,
  BacktestResponse,
  MarketTwinResponse,
  MonteCarloResponse,
  NotificationItem,
  PortfolioGroupItem,
  PortfolioOptimizationResponse,
  PriceAlertItem,
  ReplaySessionResponse,
  RiskAnalysisResponse,
  SavedChartLayoutItem,
  TradingJournalResponse,
} from "../types/quant";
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

export async function fetchAdvancedDashboard(
  refresh = false
): Promise<AdvancedDashboardData> {
  const { data } = await apiClient.get<AdvancedDashboardData>(
    "/markets/dashboard",
    { params: { refresh } }
  );
  return data;
}

export async function compareStocks(
  symbols: string,
  period = "6mo"
): Promise<StockComparisonResponse> {
  const { data } = await apiClient.get<StockComparisonResponse>(
    "/markets/compare",
    { params: { symbols, period } }
  );
  return data;
}

export async function fetchStockDetail(
  exchange: ExchangeCode,
  symbol: string,
  interval = "1d",
  period = "6mo"
): Promise<StockDetailResponse> {
  const { data } = await apiClient.get<StockDetailResponse>(
    `/markets/stocks/${exchange}/${encodeURIComponent(symbol)}/detail`,
    { params: { interval, period } }
  );
  return data;
}

export async function fetchScreenerAdvanced(params: Record<string, unknown>) {
  const { data } = await apiClient.get<ScreenerResponse>("/screener", { params });
  return data;
}

export async function fetchForecastAccountability(
  symbol?: string,
  evaluateNow = true
): Promise<PredictionAccountabilityResponse> {
  const { data } = await apiClient.get<PredictionAccountabilityResponse>(
    "/ai/accountability",
    { params: { symbol, evaluate_now: evaluateNow } }
  );
  return data;
}

export async function triggerEvaluateForecasts(): Promise<{ evaluated_count: number }> {
  const { data } = await apiClient.post<{ evaluated_count: number }>("/ai/evaluate");
  return data;
}

export async function fetchStockDna(
  exchange: ExchangeCode,
  symbol: string
): Promise<StockDnaResponse> {
  const { data } = await apiClient.get<StockDnaResponse>(
    `/ai/dna/${exchange}/${encodeURIComponent(symbol)}`
  );
  return data;
}

export async function runRiskAnalyzer(payload: {
  portfolio_id?: string;
  holdings?: { symbol: string; exchange: ExchangeCode; value: number }[];
  benchmark_symbol?: string;
}): Promise<RiskAnalysisResponse> {
  const { data } = await apiClient.post<RiskAnalysisResponse>(
    "/quant/risk-analyze",
    payload
  );
  return data;
}

export async function runMonteCarlo(payload: {
  symbol: string;
  exchange: ExchangeCode;
  initial_capital: number;
  horizon_days: number;
  num_simulations: number;
}): Promise<MonteCarloResponse> {
  const { data } = await apiClient.post<MonteCarloResponse>(
    "/quant/monte-carlo",
    payload
  );
  return data;
}

export async function optimizePortfolio(payload: {
  assets: { symbol: string; exchange: ExchangeCode }[];
  risk_free_rate_pct?: number;
}): Promise<PortfolioOptimizationResponse> {
  const { data } = await apiClient.post<PortfolioOptimizationResponse>(
    "/quant/optimize",
    payload
  );
  return data;
}

export async function runBacktest(payload: {
  symbol: string;
  exchange: ExchangeCode;
  strategy: string;
  period: string;
  initial_capital: number;
  commission_bps: number;
  fast_window?: number;
  slow_window?: number;
}): Promise<BacktestResponse> {
  const { data } = await apiClient.post<BacktestResponse>(
    "/quant/backtest",
    payload
  );
  return data;
}

export async function runMarketTwin(payload: {
  scenario: string;
  portfolio_id?: string;
  holdings?: { symbol: string; exchange: ExchangeCode; value: number }[];
  custom_market_shock_pct?: number;
  custom_usd_inr_shock_pct?: number;
  custom_rate_shock_bps?: number;
}): Promise<MarketTwinResponse> {
  const { data } = await apiClient.post<MarketTwinResponse>(
    "/quant/market-twin",
    payload
  );
  return data;
}

export async function fetchMarketReplay(
  exchange: ExchangeCode,
  symbol: string,
  period = "6mo"
): Promise<ReplaySessionResponse> {
  const { data } = await apiClient.get<ReplaySessionResponse>(
    `/quant/replay/${exchange}/${encodeURIComponent(symbol)}`,
    { params: { period } }
  );
  return data;
}

export async function queryResearchAssistant(payload: {
  question: string;
  symbol?: string;
  exchange?: ExchangeCode;
}): Promise<AssistantQueryResponse> {
  const { data } = await apiClient.post<AssistantQueryResponse>(
    "/quant/assistant",
    payload
  );
  return data;
}

export async function fetchAlerts(): Promise<PriceAlertItem[]> {
  const { data } = await apiClient.get<PriceAlertItem[]>("/alerts");
  return data;
}

export async function createAlert(payload: {
  symbol: string;
  exchange: ExchangeCode;
  condition_type: string;
  threshold_value: number;
  note?: string;
}): Promise<PriceAlertItem> {
  const { data } = await apiClient.post<PriceAlertItem>("/alerts", payload);
  return data;
}

export async function toggleAlert(alertId: string): Promise<{ id: string; is_active: boolean }> {
  const { data } = await apiClient.patch<{ id: string; is_active: boolean }>(
    `/alerts/${alertId}/toggle`
  );
  return data;
}

export async function deleteAlert(alertId: string): Promise<void> {
  await apiClient.delete(`/alerts/${alertId}`);
}

export async function evaluateAlertsNow(): Promise<{
  checked: number;
  triggered_count: number;
  triggered: { alert_id: string; symbol: string; message: string }[];
}> {
  const { data } = await apiClient.post("/alerts/evaluate");
  return data;
}

export async function fetchNotifications(): Promise<{
  unread_count: number;
  items: NotificationItem[];
}> {
  const { data } = await apiClient.get("/notifications");
  return data;
}

export async function markAllNotificationsRead(): Promise<void> {
  await apiClient.post("/notifications/read-all");
}

export async function fetchPortfolios(): Promise<PortfolioGroupItem[]> {
  const { data } = await apiClient.get<PortfolioGroupItem[]>("/portfolios");
  return data;
}

export async function createPortfolio(payload: {
  name: string;
  description?: string;
  benchmark_symbol: string;
  currency: string;
}): Promise<{ id: string }> {
  const { data } = await apiClient.post<{ id: string }>("/portfolios", payload);
  return data;
}

export async function addPortfolioHolding(
  portfolioId: string,
  payload: {
    symbol: string;
    exchange: ExchangeCode;
    quantity: number;
    avg_price: number;
    notes?: string;
  }
): Promise<void> {
  await apiClient.post(`/portfolios/${portfolioId}/holdings`, payload);
}

export async function deletePortfolioHolding(
  portfolioId: string,
  holdingId: string
): Promise<void> {
  await apiClient.delete(`/portfolios/${portfolioId}/holdings/${holdingId}`);
}

export async function deletePortfolio(portfolioId: string): Promise<void> {
  await apiClient.delete(`/portfolios/${portfolioId}`);
}

export async function downloadPortfolioCsv(portfolioId: string, name: string): Promise<void> {
  const { data } = await apiClient.get(`/portfolios/${portfolioId}/export/csv`, {
    responseType: "blob",
  });
  const url = URL.createObjectURL(new Blob([data]));
  const a = document.createElement("a");
  a.href = url;
  a.download = `portfolio_${name.replace(/\s+/g, "_")}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export async function fetchJournal(): Promise<TradingJournalResponse> {
  const { data } = await apiClient.get<TradingJournalResponse>("/journal");
  return data;
}

export async function createJournalEntry(payload: {
  symbol: string;
  exchange: ExchangeCode;
  side: "BUY" | "SELL";
  quantity: number;
  entry_price: number;
  exit_price?: number;
  strategy_tag?: string;
  emotion_tag?: string;
  setup_notes?: string;
  lessons_learned?: string;
}): Promise<void> {
  await apiClient.post("/journal", payload);
}

export async function syncOrdersToJournal(): Promise<{ imported: number }> {
  const { data } = await apiClient.post<{ imported: number }>(
    "/journal/sync-filled-orders"
  );
  return data;
}

export async function deleteJournalEntry(entryId: string): Promise<void> {
  await apiClient.delete(`/journal/${entryId}`);
}

export async function downloadJournalCsv(): Promise<void> {
  const { data } = await apiClient.get("/journal/export/csv", {
    responseType: "blob",
  });
  const url = URL.createObjectURL(new Blob([data]));
  const a = document.createElement("a");
  a.href = url;
  a.download = "stockvision_trading_journal.csv";
  a.click();
  URL.revokeObjectURL(url);
}

export async function fetchChartLayouts(): Promise<SavedChartLayoutItem[]> {
  const { data } = await apiClient.get<SavedChartLayoutItem[]>("/charts/layouts");
  return data;
}

export async function saveChartLayout(payload: {
  name: string;
  symbol: string;
  exchange: ExchangeCode;
  interval: string;
  period: string;
  chart_type: string;
  config: Record<string, unknown>;
}): Promise<SavedChartLayoutItem> {
  const { data } = await apiClient.post<SavedChartLayoutItem>(
    "/charts/layouts",
    payload
  );
  return data;
}

export async function deleteChartLayout(layoutId: string): Promise<void> {
  await apiClient.delete(`/charts/layouts/${layoutId}`);
}
