import type { AccountType } from "./auth";
import type { ExchangeCode } from "./markets";

export type OrderSide = "BUY" | "SELL";
export type OrderType = "MARKET" | "LIMIT" | "STOP_LOSS";
export type OrderStatus =
  | "PENDING"
  | "FILLED"
  | "PARTIAL"
  | "CANCELLED"
  | "REJECTED";

export interface OrderItem {
  id: string;
  account_id: string;
  account_type: AccountType;
  symbol: string;
  exchange: ExchangeCode;
  side: OrderSide;
  order_type: OrderType;
  quantity: string;
  limit_price: string | null;
  stop_price: string | null;
  status: OrderStatus;
  rejection_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface TradeFill {
  id: string;
  order_id: string;
  account_id: string;
  symbol: string;
  exchange: ExchangeCode;
  side: OrderSide;
  order_type: OrderType;
  executed_price: string;
  executed_qty: string;
  fees: string;
  executed_at: string;
}

export interface OrderExecutionResponse {
  order: OrderItem;
  trade: TradeFill | null;
  reference_price: string;
  quote_source: string;
  cash_balance_after: string;
  message: string;
}

export interface PortfolioPosition {
  symbol: string;
  exchange: ExchangeCode;
  currency: string;
  quantity: string;
  avg_entry_price: string;
  current_price: string | null;
  fx_rate_to_account: string;
  market_value_account: string | null;
  unrealized_pnl_account: string | null;
  unrealized_pnl_pct: string | null;
  realized_pnl_account: string;
  quote_source: string | null;
}

export interface PortfolioSummary {
  account_id: string;
  account_type: AccountType;
  currency: string;
  cash_balance: string;
  holdings_market_value: string;
  total_equity: string;
  total_unrealized_pnl: string;
  total_realized_pnl: string;
  open_positions_count: number;
  pending_orders_count: number;
  positions: PortfolioPosition[];
}

export interface RiskRule {
  account_id: string;
  max_position_pct: string;
  max_daily_loss: string;
  max_open_orders: number;
  require_stop_loss: boolean;
  kill_switch_active: boolean;
}
