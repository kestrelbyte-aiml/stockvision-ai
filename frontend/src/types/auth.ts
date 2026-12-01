export type AccountType = "DEMO" | "LIVE";

export interface RiskRuleSummary {
  max_position_pct: string;
  max_daily_loss: string;
  max_open_orders: number;
  require_stop_loss: boolean;
  kill_switch_active: boolean;
}

export interface BrokerConnectionSummary {
  broker_provider: string;
  status: string;
  token_expires_at: string | null;
}

export interface TradingAccount {
  id: string;
  user_id: string;
  account_type: AccountType;
  label: string;
  broker_name: string;
  cash_balance: string;
  currency: string;
  is_active: boolean;
  is_selected: boolean;
  broker_connection: BrokerConnectionSummary | null;
  risk_rule: RiskRuleSummary | null;
  created_at: string;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  preferred_currency: string;
  active_account_id: string | null;
  is_active: boolean;
  created_at: string;
}

export interface AuthSession {
  access_token: string;
  token_type: string;
  user: UserProfile;
  accounts: TradingAccount[];
  active_account: TradingAccount | null;
}

export interface LedgerTransaction {
  id: string;
  account_id: string;
  entry_type: string;
  amount: string;
  balance_after: string;
  reference_id: string | null;
  description: string | null;
  created_at: string;
}

export interface AccountSwitchResponse {
  message: string;
  active_account: TradingAccount;
}
