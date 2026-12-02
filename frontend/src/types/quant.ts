import type { ExchangeCode } from "./markets";

export interface RiskAnalysisResponse {
  as_of_utc: string;
  observations: number;
  currency: string;
  total_value: number;
  benchmark_symbol: string;
  metrics: {
    annualized_return_pct: number;
    daily_volatility_pct: number;
    annualized_volatility_pct: number;
    beta: number | null;
    sharpe_ratio: number;
    sortino_ratio: number;
    max_drawdown_pct: number;
    var_95_daily_pct: number;
    var_99_daily_pct: number;
    cvar_95_daily_pct: number;
    var_95_amount: number;
    cvar_95_amount: number;
    risk_free_rate_pct: number;
  };
  weights: { asset: string; weight_pct: number; value: number }[];
  correlation_labels: string[];
  correlation_matrix: number[][];
}

export interface MonteCarloResponse {
  symbol: string;
  exchange: string;
  currency: string;
  last_price: number;
  initial_capital: number;
  horizon_days: number;
  num_simulations: number;
  empirical_daily_drift_pct: number;
  empirical_annual_vol_pct: number;
  summary: {
    median_terminal: number;
    p5_worst_case: number;
    p95_best_case: number;
    probability_of_profit_pct: number;
    probability_10pct_drawdown_pct: number;
  };
  fan_series: {
    day: number;
    p5: number;
    p25: number;
    median: number;
    p75: number;
    p95: number;
  }[];
  terminal_distribution: { bucket: string; count: number }[];
}

export interface PortfolioOptimizationResponse {
  observations: number;
  assets: string[];
  risk_free_rate_pct: number;
  portfolios: {
    strategy: string;
    expected_return_pct: number;
    annual_volatility_pct: number;
    sharpe_ratio: number;
    allocations: { asset: string; weight_pct: number }[];
  }[];
  efficient_frontier: {
    expected_return_pct: number;
    volatility_pct: number;
    sharpe_ratio: number;
  }[];
}

export interface BacktestResponse {
  run_id: string;
  symbol: string;
  exchange: string;
  currency: string;
  strategy: string;
  metrics: {
    total_return_pct: number;
    buy_and_hold_return_pct: number;
    alpha_vs_buy_hold_pct: number;
    cagr_pct: number;
    sharpe_ratio: number;
    max_drawdown_pct: number;
    trade_count: number;
    win_rate_pct: number;
    profit_factor: number;
    final_equity: number;
  };
  equity_curve: {
    date: string;
    strategy_equity: number;
    buy_hold_equity: number;
  }[];
  trades: {
    entry_date: string;
    exit_date: string;
    entry_price: number;
    exit_price: number;
    return_pct: number;
  }[];
}

export interface MarketTwinResponse {
  scenario: string;
  description: string;
  currency: string;
  parameters: {
    market_shock_pct: number;
    usd_inr_shock_pct: number;
    rate_shock_bps: number;
  };
  total_value_before: number;
  total_value_after: number;
  projected_pnl: number;
  projected_impact_pct: number;
  holdings: {
    symbol: string;
    exchange: string;
    sector: string;
    empirical_beta: number;
    value_before: number;
    value_after: number;
    projected_impact_pct: number;
    projected_pnl: number;
  }[];
  methodology: string;
}

export interface ReplaySessionResponse {
  symbol: string;
  exchange: string;
  currency: string;
  total_bars: number;
  default_cursor: number;
  bars: {
    time: number;
    date: string;
    open: number;
    high: number;
    low: number;
    close: number;
    volume: number;
    sma20: number | null;
    sma50: number | null;
    rsi14: number | null;
  }[];
  lookahead_guarantee: string;
}

export interface AssistantQueryResponse {
  question: string;
  resolved_symbol: string | null;
  resolved_exchange: string | null;
  answered_at_utc: string;
  answer_markdown: string;
  citations: { type: string; label: string; detail: string }[];
}

export interface PriceAlertItem {
  id: string;
  symbol: string;
  exchange: ExchangeCode;
  condition_type: string;
  threshold_value: number;
  note: string | null;
  is_active: boolean;
  triggered_count: number;
  last_triggered_at: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  category: string;
  symbol: string | null;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface PortfolioGroupItem {
  id: string;
  name: string;
  description: string | null;
  benchmark_symbol: string;
  benchmark_quote: {
    symbol: string;
    last_price: number;
    change_percent: number;
  } | null;
  currency: string;
  total_invested: number;
  total_value: number;
  total_pnl: number;
  total_pnl_pct: number;
  holdings: {
    id: string;
    symbol: string;
    exchange: string;
    name: string;
    sector: string;
    quantity: number;
    avg_price: number;
    last_price: number;
    day_change_percent: number;
    invested_value: number;
    current_value: number;
    unrealized_pnl: number;
    unrealized_pnl_pct: number;
    notes: string | null;
  }[];
  sector_allocation: { sector: string; value: number; weight_pct: number }[];
  created_at: string;
}

export interface TradingJournalResponse {
  analytics: {
    total_entries: number;
    closed_trades: number;
    total_realized_pnl: number;
    win_rate_pct: number;
    avg_win: number;
    avg_loss: number;
    risk_reward_ratio: number;
    profit_factor: number;
    monthly_pnl: { month: string; pnl: number }[];
    strategy_breakdown: {
      strategy: string;
      trades: number;
      win_rate_pct: number;
      total_pnl: number;
    }[];
  };
  entries: {
    id: string;
    symbol: string;
    exchange: string;
    side: "BUY" | "SELL";
    quantity: number;
    entry_price: number;
    exit_price: number | null;
    realized_pnl: number | null;
    strategy_tag: string | null;
    emotion_tag: string | null;
    setup_notes: string | null;
    lessons_learned: string | null;
    trade_date: string;
  }[];
}

export interface SavedChartLayoutItem {
  id: string;
  name: string;
  symbol: string;
  exchange: string;
  interval: string;
  period: string;
  chart_type: string;
  config: Record<string, unknown>;
  created_at: string;
}
