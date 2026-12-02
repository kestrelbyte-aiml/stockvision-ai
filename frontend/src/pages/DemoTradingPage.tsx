import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import axios from "axios";
import {
  AlertTriangle,
  BarChart3,
  Briefcase,
  CheckCircle2,
  Power,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Wallet,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  cancelPendingOrder,
  evaluatePendingOrders,
  fetchMarketQuote,
  fetchOrders,
  fetchPortfolio,
  fetchRiskRules,
  fetchTrades,
  placeDemoOrder,
  resetDemoAccount,
  updateRiskRules,
} from "../services/api";
import type { ExchangeCode, MarketQuote } from "../types/markets";
import type {
  OrderItem,
  OrderSide,
  OrderType,
  PortfolioSummary,
  RiskRule,
  TradeFill,
} from "../types/trading";
import { formatMoney } from "../utils/format";

const QUICK_TRADE_SYMBOLS: { symbol: string; exchange: ExchangeCode }[] = [
  { symbol: "RELIANCE", exchange: "NSE" },
  { symbol: "TCS", exchange: "NSE" },
  { symbol: "HDFCBANK", exchange: "NSE" },
  { symbol: "AAPL", exchange: "NASDAQ" },
  { symbol: "NVDA", exchange: "NASDAQ" },
  { symbol: "USDINR", exchange: "FOREX" },
  { symbol: "EURUSD", exchange: "FOREX" },
];

export function DemoTradingPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { accounts, activeAccount, selectAccount, refreshSession } = useAuth();

  const [symbol, setSymbol] = useState<string>(
    searchParams.get("symbol")?.toUpperCase() || "RELIANCE"
  );
  const [exchange, setExchange] = useState<ExchangeCode>(
    (searchParams.get("exchange")?.toUpperCase() as ExchangeCode) || "NSE"
  );
  const [side, setSide] = useState<OrderSide>("BUY");
  const [orderType, setOrderType] = useState<OrderType>("MARKET");
  const [quantity, setQuantity] = useState<string>("10");
  const [limitPrice, setLimitPrice] = useState<string>("");
  const [stopPrice, setStopPrice] = useState<string>("");

  const [quote, setQuote] = useState<MarketQuote | null>(null);
  const [quoteError, setQuoteError] = useState<string | null>(null);
  const [portfolio, setPortfolio] = useState<PortfolioSummary | null>(null);
  const [orders, setOrders] = useState<OrderItem[]>([]);
  const [trades, setTrades] = useState<TradeFill[]>([]);
  const [riskRule, setRiskRule] = useState<RiskRule | null>(null);

  const [maxPosPct, setMaxPosPct] = useState<string>("25");
  const [maxDailyLoss, setMaxDailyLoss] = useState<string>("50000");
  const [maxOpenOrders, setMaxOpenOrders] = useState<string>("20");
  const [requireStopLoss, setRequireStopLoss] = useState<boolean>(false);

  const [activeTab, setActiveTab] = useState<
    "holdings" | "orders" | "trades" | "risk"
  >("holdings");
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [orderMessage, setOrderMessage] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [loadingAll, setLoadingAll] = useState<boolean>(true);

  const isDemo = activeAccount?.account_type === "DEMO";
  const demoAccount = accounts.find((a) => a.account_type === "DEMO");

  const loadTradingState = useCallback(async () => {
    setLoadingAll(true);
    try {
      const [portRes, ordRes, trdRes, riskRes] = await Promise.all([
        fetchPortfolio(),
        fetchOrders(),
        fetchTrades(),
        fetchRiskRules(),
      ]);
      setPortfolio(portRes);
      setOrders(ordRes);
      setTrades(trdRes);
      setRiskRule(riskRes);
      setMaxPosPct(String(Number(riskRes.max_position_pct)));
      setMaxDailyLoss(String(Number(riskRes.max_daily_loss)));
      setMaxOpenOrders(String(riskRes.max_open_orders));
      setRequireStopLoss(riskRes.require_stop_loss);
    } finally {
      setLoadingAll(false);
    }
  }, []);

  const loadQuote = useCallback(async () => {
    setQuoteError(null);
    try {
      const q = await fetchMarketQuote(symbol, exchange);
      setQuote(q);
    } catch (err) {
      setQuote(null);
      if (axios.isAxiosError(err) && typeof err.response?.data?.detail === "string") {
        setQuoteError(err.response.data.detail);
      } else {
        setQuoteError("Market quote unavailable.");
      }
    }
  }, [symbol, exchange]);

  useEffect(() => {
    void loadTradingState();
  }, [loadTradingState, activeAccount?.id]);

  useEffect(() => {
    void loadQuote();
  }, [loadQuote]);

  const handleSubmitOrder = async (e: FormEvent) => {
    e.preventDefault();
    setOrderMessage(null);
    setSubmitting(true);
    try {
      const res = await placeDemoOrder({
        symbol,
        exchange,
        side,
        order_type: orderType,
        quantity: Number(quantity),
        limit_price:
          orderType === "LIMIT" && limitPrice ? Number(limitPrice) : undefined,
        stop_price:
          (orderType === "STOP_LOSS" || stopPrice) && stopPrice
            ? Number(stopPrice)
            : undefined,
      });
      setOrderMessage({ type: "success", text: res.message });
      await Promise.all([loadTradingState(), refreshSession()]);
    } catch (err) {
      if (axios.isAxiosError(err) && typeof err.response?.data?.detail === "string") {
        setOrderMessage({ type: "error", text: err.response.data.detail });
      } else {
        setOrderMessage({ type: "error", text: "Order failed." });
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleEvaluatePending = async () => {
    await evaluatePendingOrders();
    await Promise.all([loadTradingState(), refreshSession()]);
  };

  const handleCancelOrder = async (orderId: string) => {
    await cancelPendingOrder(orderId);
    await loadTradingState();
  };

  const handleSaveRiskRules = async (e: FormEvent) => {
    e.preventDefault();
    const updated = await updateRiskRules({
      max_position_pct: Number(maxPosPct),
      max_daily_loss: Number(maxDailyLoss),
      max_open_orders: Number(maxOpenOrders),
      require_stop_loss: requireStopLoss,
    });
    setRiskRule(updated);
    setOrderMessage({ type: "success", text: "Risk rules updated." });
  };

  const handleToggleKillSwitch = async () => {
    if (!riskRule) return;
    const updated = await updateRiskRules({
      kill_switch_active: !riskRule.kill_switch_active,
    });
    setRiskRule(updated);
  };

  const handleResetDemo = async () => {
    await resetDemoAccount();
    setOrderMessage({
      type: "success",
      text: "Demo account reset to ₹10,00,000.00 virtual capital.",
    });
    await Promise.all([loadTradingState(), refreshSession()]);
  };

  if (!isDemo) {
    return (
      <div className="max-w-3xl mx-auto rounded-2xl bg-accentRose/10 border border-accentRose/40 p-7 space-y-4">
        <div className="flex items-center gap-3 text-rose-200">
          <ShieldAlert className="h-6 w-6 text-accentRose" />
          <h2 className="text-xl font-semibold">
            Account Isolation Guardrail Active (LIVE Mode Selected)
          </h2>
        </div>
        <p className="text-sm text-slate-300 leading-relaxed">
          Paper/virtual trading is strictly isolated to your{" "}
          <strong>DEMO</strong> account. Your <strong>LIVE</strong> account
          cannot execute paper trades or access virtual funds (live broker
          execution is coming in Phase 7).
        </p>
        {demoAccount && (
          <button
            type="button"
            onClick={() => void selectAccount(demoAccount.id)}
            className="inline-flex items-center gap-2 rounded-lg bg-accentBlue hover:bg-blue-600 px-4 py-2.5 text-sm font-medium text-white"
          >
            <Wallet className="h-4 w-4" />
            Switch to Virtual Demo Account (₹10,00,000)
          </button>
        )}
      </div>
    );
  }

  const currency = portfolio?.currency || "INR";
  const estNotionalNative =
    quote && Number(quantity) > 0
      ? (orderType === "LIMIT" && limitPrice
          ? Number(limitPrice)
          : quote.last_price) * Number(quantity)
      : 0;

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-white flex items-center gap-2">
            <Briefcase className="h-5 w-5 text-accentBlue" />
            Demo Trading &amp; Portfolio Terminal
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Virtual ₹10,00,000 paper execution powered by verified market quotes
            and strict pre-trade risk limits.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void Promise.all([loadTradingState(), loadQuote()])}
          disabled={loadingAll}
          className="inline-flex items-center gap-1.5 rounded-lg bg-elevated hover:bg-slate-800 border border-borderSubtle px-3 py-2 text-xs text-slate-200"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loadingAll ? "animate-spin" : ""}`} />
          Refresh Portfolio
        </button>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <div className="rounded-xl bg-panel border border-borderSubtle p-4">
          <p className="text-[11px] text-slate-400">Total Account Equity</p>
          <p className="text-lg font-semibold text-white tabular-nums mt-1">
            {portfolio
              ? formatMoney(portfolio.total_equity, currency)
              : "—"}
          </p>
        </div>
        <div className="rounded-xl bg-panel border border-borderSubtle p-4">
          <p className="text-[11px] text-slate-400">Available Virtual Cash</p>
          <p className="text-lg font-semibold text-accentBlue tabular-nums mt-1">
            {portfolio
              ? formatMoney(portfolio.cash_balance, currency)
              : "—"}
          </p>
        </div>
        <div className="rounded-xl bg-panel border border-borderSubtle p-4">
          <p className="text-[11px] text-slate-400">Holdings Market Value</p>
          <p className="text-lg font-semibold text-white tabular-nums mt-1">
            {portfolio
              ? formatMoney(portfolio.holdings_market_value, currency)
              : "—"}
          </p>
        </div>
        <div className="rounded-xl bg-panel border border-borderSubtle p-4">
          <p className="text-[11px] text-slate-400">Unrealized P&amp;L</p>
          <p
            className={`text-lg font-semibold tabular-nums mt-1 ${
              Number(portfolio?.total_unrealized_pnl ?? 0) >= 0
                ? "text-accentEmerald"
                : "text-accentRose"
            }`}
          >
            {portfolio
              ? formatMoney(portfolio.total_unrealized_pnl, currency)
              : "—"}
          </p>
        </div>
        <div className="rounded-xl bg-panel border border-borderSubtle p-4">
          <p className="text-[11px] text-slate-400">Realized P&amp;L</p>
          <p
            className={`text-lg font-semibold tabular-nums mt-1 ${
              Number(portfolio?.total_realized_pnl ?? 0) >= 0
                ? "text-accentEmerald"
                : "text-accentRose"
            }`}
          >
            {portfolio
              ? formatMoney(portfolio.total_realized_pnl, currency)
              : "—"}
          </p>
        </div>
      </div>

      {/* Main Grid: Order Ticket + Holdings/Orders/Trades/Risk */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        {/* Order Ticket */}
        <div className="rounded-xl bg-panel border border-borderSubtle p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">
              Paper Order Ticket
            </h3>
            {riskRule?.kill_switch_active && (
              <span className="rounded bg-accentRose/20 text-rose-200 px-2 py-0.5 text-[10px] font-semibold">
                KILL SWITCH ON
              </span>
            )}
          </div>

          <div className="flex flex-wrap gap-1.5">
            {QUICK_TRADE_SYMBOLS.map((q) => (
              <button
                key={`${q.exchange}-${q.symbol}`}
                type="button"
                onClick={() => {
                  setSymbol(q.symbol);
                  setExchange(q.exchange);
                }}
                className={`rounded px-2 py-1 text-[10px] font-mono ${
                  symbol === q.symbol && exchange === q.exchange
                    ? "bg-accentBlue text-white"
                    : "bg-canvas text-slate-300 border border-borderSubtle hover:bg-elevated"
                }`}
              >
                {q.symbol}.{q.exchange}
              </button>
            ))}
          </div>

          {/* Quote Box */}
          <div className="rounded-lg bg-canvas border border-borderSubtle p-3">
            {quote ? (
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs font-semibold text-white">
                    {quote.symbol} ({quote.exchange})
                  </p>
                  <p className="text-[10px] font-mono text-amber-200/90 mt-0.5">
                    {quote.source} • {quote.feed_type}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-base font-semibold text-white tabular-nums">
                    {formatMoney(quote.last_price, quote.currency)}
                  </p>
                  <p
                    className={`text-[11px] font-mono ${
                      quote.change >= 0 ? "text-accentEmerald" : "text-accentRose"
                    }`}
                  >
                    {quote.change >= 0 ? "+" : ""}
                    {quote.change_percent.toFixed(2)}%
                  </p>
                </div>
              </div>
            ) : (
              <p className="text-xs text-rose-300">
                {quoteError || "Loading verified quote..."}
              </p>
            )}
          </div>

          <form onSubmit={handleSubmitOrder} className="space-y-3">
            {/* BUY / SELL */}
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setSide("BUY")}
                className={`rounded-lg py-2 text-xs font-semibold transition ${
                  side === "BUY"
                    ? "bg-accentEmerald text-slate-950"
                    : "bg-canvas text-slate-300 border border-borderSubtle"
                }`}
              >
                BUY
              </button>
              <button
                type="button"
                onClick={() => setSide("SELL")}
                className={`rounded-lg py-2 text-xs font-semibold transition ${
                  side === "SELL"
                    ? "bg-accentRose text-white"
                    : "bg-canvas text-slate-300 border border-borderSubtle"
                }`}
              >
                SELL
              </button>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Symbol
                </label>
                <input
                  type="text"
                  required
                  value={symbol}
                  onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-2 text-xs text-white font-mono"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Exchange
                </label>
                <select
                  value={exchange}
                  onChange={(e) => setExchange(e.target.value as ExchangeCode)}
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-2 text-xs text-white"
                >
                  <option value="NSE">NSE</option>
                  <option value="BSE">BSE</option>
                  <option value="NASDAQ">NASDAQ</option>
                  <option value="NYSE">NYSE</option>
                  <option value="FOREX">FOREX</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Order Type
                </label>
                <select
                  value={orderType}
                  onChange={(e) => setOrderType(e.target.value as OrderType)}
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-2 text-xs text-white"
                >
                  <option value="MARKET">MARKET</option>
                  <option value="LIMIT">LIMIT</option>
                  <option value="STOP_LOSS">STOP_LOSS</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Quantity
                </label>
                <input
                  type="number"
                  min="1"
                  step="1"
                  required
                  value={quantity}
                  onChange={(e) => setQuantity(e.target.value)}
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-2 text-xs text-white font-mono"
                />
              </div>
            </div>

            {orderType === "LIMIT" && (
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Limit Price ({quote?.currency ?? "INR"})
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  required
                  value={limitPrice}
                  onChange={(e) => setLimitPrice(e.target.value)}
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-2 text-xs text-white font-mono"
                />
              </div>
            )}

            {(orderType === "STOP_LOSS" || riskRule?.require_stop_loss) && (
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Stop-Loss Trigger Price ({quote?.currency ?? "INR"})
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  required={orderType === "STOP_LOSS" || riskRule?.require_stop_loss}
                  value={stopPrice}
                  onChange={(e) => setStopPrice(e.target.value)}
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-2 text-xs text-white font-mono"
                />
              </div>
            )}

            {quote && estNotionalNative > 0 && (
              <div className="rounded-lg bg-elevated/50 border border-borderSubtle p-2.5 text-[11px] text-slate-300 space-y-1 font-mono">
                <div className="flex justify-between">
                  <span>Est. Order Value:</span>
                  <span>{formatMoney(estNotionalNative, quote.currency)}</span>
                </div>
                <div className="flex justify-between text-slate-400">
                  <span>Simulated Fee (0.03%):</span>
                  <span>
                    {quote.currency}{" "}
                    {(estNotionalNative * 0.0003).toFixed(2)}
                  </span>
                </div>
              </div>
            )}

            {orderMessage && (
              <div
                className={`rounded-lg border px-3 py-2 text-xs flex items-start gap-2 ${
                  orderMessage.type === "success"
                    ? "bg-accentEmerald/15 border-accentEmerald/30 text-emerald-200"
                    : "bg-accentRose/15 border-accentRose/30 text-rose-200"
                }`}
              >
                {orderMessage.type === "success" ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
                ) : (
                  <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                )}
                <span>{orderMessage.text}</span>
              </div>
            )}

            <button
              type="submit"
              disabled={submitting || !quote}
              className={`w-full rounded-lg py-2.5 text-xs font-semibold transition disabled:opacity-50 ${
                side === "BUY"
                  ? "bg-accentEmerald hover:bg-emerald-400 text-slate-950"
                  : "bg-accentRose hover:bg-rose-500 text-white"
              }`}
            >
              {submitting
                ? "Submitting..."
                : `Submit Paper ${side} ${orderType}`}
            </button>
          </form>
        </div>

        {/* Right Workspace Tabs */}
        <div className="lg:col-span-2 rounded-xl bg-panel border border-borderSubtle overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 border-b border-borderSubtle bg-elevated/40">
            <div className="flex gap-1.5">
              {(
                [
                  ["holdings", `Holdings (${portfolio?.open_positions_count ?? 0})`],
                  ["orders", `Orders (${orders.length})`],
                  ["trades", `History (${trades.length})`],
                  ["risk", "Risk & Reset"],
                ] as const
              ).map(([tabKey, label]) => (
                <button
                  key={tabKey}
                  type="button"
                  onClick={() => setActiveTab(tabKey)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    activeTab === tabKey
                      ? "bg-accentBlue text-white"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            {activeTab === "orders" && (portfolio?.pending_orders_count ?? 0) > 0 && (
              <button
                type="button"
                onClick={() => void handleEvaluatePending()}
                className="rounded-lg bg-accentAmber/20 hover:bg-accentAmber/30 text-amber-200 border border-accentAmber/40 px-2.5 py-1 text-[11px] font-medium"
              >
                Evaluate Pending Orders
              </button>
            )}
          </div>

          {activeTab === "holdings" && (
            <div className="overflow-x-auto">
              {(portfolio?.positions ?? []).length === 0 ? (
                <div className="p-8 text-center text-xs text-slate-400">
                  No open paper positions yet. Submit a BUY order on the left to
                  start building your virtual portfolio.
                </div>
              ) : (
                <table className="w-full text-left text-xs">
                  <thead className="bg-elevated/60 text-slate-400 uppercase text-[11px]">
                    <tr>
                      <th className="px-4 py-2.5">Symbol</th>
                      <th className="px-4 py-2.5 text-right">Qty</th>
                      <th className="px-4 py-2.5 text-right">Avg Entry</th>
                      <th className="px-4 py-2.5 text-right">Live Price</th>
                      <th className="px-4 py-2.5 text-right">Value (INR)</th>
                      <th className="px-4 py-2.5 text-right">Unrealized P&amp;L</th>
                      <th className="px-4 py-2.5 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-borderSubtle">
                    {(portfolio?.positions ?? []).map((p) => {
                      const pnl = Number(p.unrealized_pnl_account ?? 0);
                      return (
                        <tr
                          key={`${p.exchange}-${p.symbol}`}
                          className="hover:bg-elevated/30"
                        >
                          <td className="px-4 py-2.5">
                            <p className="font-semibold text-white">{p.symbol}</p>
                            <p className="text-[10px] font-mono text-accentCyan">
                              {p.exchange}
                            </p>
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                            {Number(p.quantity)}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                            {formatMoney(p.avg_entry_price, p.currency)}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                            {p.current_price
                              ? formatMoney(p.current_price, p.currency)
                              : "Unavailable"}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums text-white">
                            {p.market_value_account
                              ? formatMoney(p.market_value_account, currency)
                              : "—"}
                          </td>
                          <td
                            className={`px-4 py-2.5 text-right font-mono tabular-nums ${
                              pnl >= 0 ? "text-accentEmerald" : "text-accentRose"
                            }`}
                          >
                            {p.unrealized_pnl_account
                              ? `${formatMoney(p.unrealized_pnl_account, currency)} (${p.unrealized_pnl_pct}%)`
                              : "—"}
                          </td>
                          <td className="px-4 py-2.5 text-right space-x-1.5">
                            <button
                              type="button"
                              onClick={() => {
                                setSymbol(p.symbol);
                                setExchange(p.exchange);
                                setSide("SELL");
                                setQuantity(String(Number(p.quantity)));
                              }}
                              className="rounded bg-accentRose/15 hover:bg-accentRose/25 text-rose-200 px-2 py-1 text-[11px]"
                            >
                              Sell
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                navigate(
                                  `/markets?symbol=${p.symbol}&exchange=${p.exchange}`
                                )
                              }
                              className="inline-flex items-center rounded bg-accentBlue/15 text-accentBlue p-1"
                              title="Open Chart"
                            >
                              <BarChart3 className="h-3.5 w-3.5" />
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {activeTab === "orders" && (
            <div className="overflow-x-auto">
              {orders.length === 0 ? (
                <div className="p-8 text-center text-xs text-slate-400">
                  No orders submitted yet.
                </div>
              ) : (
                <table className="w-full text-left text-xs">
                  <thead className="bg-elevated/60 text-slate-400 uppercase text-[11px]">
                    <tr>
                      <th className="px-4 py-2.5">Symbol</th>
                      <th className="px-4 py-2.5">Side / Type</th>
                      <th className="px-4 py-2.5 text-right">Qty</th>
                      <th className="px-4 py-2.5 text-right">Target Price</th>
                      <th className="px-4 py-2.5 text-center">Status</th>
                      <th className="px-4 py-2.5 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-borderSubtle">
                    {orders.map((o) => (
                      <tr key={o.id} className="hover:bg-elevated/30">
                        <td className="px-4 py-2.5 font-semibold text-white">
                          {o.symbol}{" "}
                          <span className="text-[10px] font-mono text-slate-400">
                            {o.exchange}
                          </span>
                        </td>
                        <td className="px-4 py-2.5 font-mono">
                          <span
                            className={
                              o.side === "BUY"
                                ? "text-accentEmerald"
                                : "text-accentRose"
                            }
                          >
                            {o.side}
                          </span>{" "}
                          • {o.order_type}
                        </td>
                        <td className="px-4 py-2.5 text-right font-mono">
                          {Number(o.quantity)}
                        </td>
                        <td className="px-4 py-2.5 text-right font-mono">
                          {o.limit_price ?? o.stop_price ?? "MKT"}
                        </td>
                        <td className="px-4 py-2.5 text-center font-mono">
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] ${
                              o.status === "FILLED"
                                ? "bg-accentEmerald/15 text-accentEmerald"
                                : o.status === "PENDING"
                                  ? "bg-accentAmber/15 text-amber-200"
                                  : "bg-slate-800 text-slate-400"
                            }`}
                          >
                            {o.status}
                          </span>
                        </td>
                        <td className="px-4 py-2.5 text-right">
                          {o.status === "PENDING" && (
                            <button
                              type="button"
                              onClick={() => void handleCancelOrder(o.id)}
                              className="rounded bg-accentRose/15 text-rose-200 px-2 py-1 text-[11px]"
                            >
                              Cancel
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {activeTab === "trades" && (
            <div className="overflow-x-auto">
              {trades.length === 0 ? (
                <div className="p-8 text-center text-xs text-slate-400">
                  No executed fills recorded yet.
                </div>
              ) : (
                <table className="w-full text-left text-xs">
                  <thead className="bg-elevated/60 text-slate-400 uppercase text-[11px]">
                    <tr>
                      <th className="px-4 py-2.5">Symbol</th>
                      <th className="px-4 py-2.5">Side</th>
                      <th className="px-4 py-2.5 text-right">Qty</th>
                      <th className="px-4 py-2.5 text-right">Fill Price</th>
                      <th className="px-4 py-2.5 text-right">Fees (INR)</th>
                      <th className="px-4 py-2.5 text-right">Executed (UTC)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-borderSubtle">
                    {trades.map((t) => (
                      <tr key={t.id} className="hover:bg-elevated/30">
                        <td className="px-4 py-2.5 font-semibold text-white">
                          {t.symbol} ({t.exchange})
                        </td>
                        <td
                          className={`px-4 py-2.5 font-mono ${
                            t.side === "BUY"
                              ? "text-accentEmerald"
                              : "text-accentRose"
                          }`}
                        >
                          {t.side}
                        </td>
                        <td className="px-4 py-2.5 text-right font-mono">
                          {Number(t.executed_qty)}
                        </td>
                        <td className="px-4 py-2.5 text-right font-mono">
                          {Number(t.executed_price).toFixed(2)}
                        </td>
                        <td className="px-4 py-2.5 text-right font-mono text-slate-400">
                          {formatMoney(t.fees, currency)}
                        </td>
                        <td className="px-4 py-2.5 text-right font-mono text-slate-400">
                          {new Date(t.executed_at)
                            .toISOString()
                            .replace("T", " ")
                            .slice(0, 19)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {activeTab === "risk" && (
            <div className="p-5 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-canvas border border-borderSubtle p-4">
                <div className="flex items-center gap-3">
                  <ShieldCheck
                    className={`h-5 w-5 ${
                      riskRule?.kill_switch_active
                        ? "text-accentRose"
                        : "text-accentEmerald"
                    }`}
                  />
                  <div>
                    <p className="text-xs font-semibold text-white">
                      Emergency Kill Switch
                    </p>
                    <p className="text-[11px] text-slate-400">
                      Immediately halts all new order submissions on this
                      account.
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => void handleToggleKillSwitch()}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
                    riskRule?.kill_switch_active
                      ? "bg-accentRose text-white"
                      : "bg-elevated text-slate-200 border border-borderSubtle"
                  }`}
                >
                  <Power className="h-3.5 w-3.5" />
                  {riskRule?.kill_switch_active
                    ? "KILL SWITCH ENGAGED (Click to Resume)"
                    : "Engage Kill Switch"}
                </button>
              </div>

              <form
                onSubmit={handleSaveRiskRules}
                className="grid grid-cols-1 sm:grid-cols-3 gap-3"
              >
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    Max Position Size (%)
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="100"
                    step="1"
                    value={maxPosPct}
                    onChange={(e) => setMaxPosPct(e.target.value)}
                    className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white font-mono"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    Max Daily Loss ({currency})
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="500"
                    value={maxDailyLoss}
                    onChange={(e) => setMaxDailyLoss(e.target.value)}
                    className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white font-mono"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    Max Open Pending Orders
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="200"
                    value={maxOpenOrders}
                    onChange={(e) => setMaxOpenOrders(e.target.value)}
                    className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white font-mono"
                  />
                </div>

                <label className="sm:col-span-2 flex items-center gap-2 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={requireStopLoss}
                    onChange={(e) => setRequireStopLoss(e.target.checked)}
                    className="rounded border-borderSubtle bg-canvas"
                  />
                  Require stop-loss price on every BUY order
                </label>

                <button
                  type="submit"
                  className="rounded-lg bg-accentBlue hover:bg-blue-600 px-3 py-2 text-xs font-medium text-white"
                >
                  Save Risk Limits
                </button>
              </form>

              <div className="pt-4 border-t border-borderSubtle flex flex-wrap items-center justify-between gap-3">
                <p className="text-xs text-slate-400">
                  Want a clean slate? Reset virtual holdings and restore
                  ₹10,00,000.00.
                </p>
                <button
                  type="button"
                  onClick={() => void handleResetDemo()}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-elevated hover:bg-slate-800 border border-borderSubtle px-3 py-2 text-xs font-medium text-amber-200"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Reset Demo to ₹10,00,000
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
