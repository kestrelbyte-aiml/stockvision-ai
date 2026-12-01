import type { AccountType } from "./auth";
import type { ExchangeCode } from "./markets";
import type { OrderSide, OrderStatus, OrderType } from "./trading";

export type BrokerProviderCode = "ZERODHA" | "UPSTOX" | "ALPACA";

export interface BrokerProviderInfo {
  provider: BrokerProviderCode;
  display_name: string;
  supported_exchanges: ExchangeCode[];
  required_fields: string[];
  supports_paper_endpoint: boolean;
  description: string;
}

export interface BrokerStatusResponse {
  account_id: string;
  account_type: AccountType;
  provider: string;
  status: string;
  cash_balance: string;
  currency: string;
}

export interface LiveOrderPreviewResponse {
  confirmation_token: string;
  expires_in_seconds: number;
  symbol: string;
  exchange: ExchangeCode;
  side: OrderSide;
  order_type: OrderType;
  quantity: string;
  reference_price: string;
  estimated_notional: string;
  currency: string;
  broker_provider: string;
  risk_checks_passed: boolean;
  warning: string;
}

export interface LiveOrderExecutionResponse {
  order_id: string;
  broker_order_id: string;
  broker_provider: string;
  status: OrderStatus;
  symbol: string;
  exchange: ExchangeCode;
  side: OrderSide;
  quantity: string;
  message: string;
}
