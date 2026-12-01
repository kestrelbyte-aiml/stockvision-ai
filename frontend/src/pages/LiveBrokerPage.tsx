import { useCallback, useEffect, useState, type FormEvent } from "react";
import axios from "axios";
import {
  AlertTriangle,
  CheckCircle2,
  KeyRound,
  Link2,
  Link2Off,
  Power,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  connectBroker,
  disconnectBroker,
  executeLiveOrder,
  fetchBrokerProviders,
  fetchBrokerStatus,
  fetchRiskRules,
  previewLiveOrder,
  syncBrokerBalance,
  updateRiskRules,
} from "../services/api";
import type {
  BrokerProviderCode,
  BrokerProviderInfo,
  BrokerStatusResponse,
  LiveOrderPreviewResponse,
} from "../types/broker";
import type { ExchangeCode } from "../types/markets";
import type { OrderSide, OrderType, RiskRule } from "../types/trading";
import { formatMoney } from "../utils/format";

export function LiveBrokerPage() {
  const { accounts, activeAccount, selectAccount, refreshSession } = useAuth();
  const isLive = activeAccount?.account_type === "LIVE";
  const liveAccount = accounts.find((a) => a.account_type === "LIVE");

  const [providers, setProviders] = useState<BrokerProviderInfo[]>([]);
  const [status, setStatus] = useState<BrokerStatusResponse | null>(null);
  const [riskRule, setRiskRule] = useState<RiskRule | null>(null);

  const [selectedProvider, setSelectedProvider] =
    useState<BrokerProviderCode>("ZERODHA");
  const [apiKey, setApiKey] = useState<string>("");
  const [apiSecret, setApiSecret] = useState<string>("");
  const [accessToken, setAccessToken] = useState<string>("");
  const [usePaperEndpoint, setUsePaperEndpoint] = useState<boolean>(true);

  const [symbol, setSymbol] = useState<string>("RELIANCE");
  const [exchange, setExchange] = useState<ExchangeCode>("NSE");
  const [side, setSide] = useState<OrderSide>("BUY");
  const [orderType, setOrderType] = useState<OrderType>("MARKET");
  const [quantity, setQuantity] = useState<string>("1");
  const [limitPrice, setLimitPrice] = useState<string>("");
  const [stopPrice, setStopPrice] = useState<string>("");

  const [preview, setPreview] = useState<LiveOrderPreviewResponse | null>(null);
  const [confirmRealCapital, setConfirmRealCapital] = useState<boolean>(false);

  const [busy, setBusy] = useState<boolean>(false);
  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadBrokerState = useCallback(async () => {
    const provs = await fetchBrokerProviders();
    setProviders(provs);
    if (!isLive) return;
    const [st, rr] = await Promise.all([fetchBrokerStatus(), fetchRiskRules()]);
    setStatus(st);
    setRiskRule(rr);
  }, [isLive]);

  useEffect(() => {
    void loadBrokerState();
  }, [loadBrokerState]);

  const activeProviderMeta = providers.find(
    (p) => p.provider === selectedProvider
  );

  useEffect(() => {
    if (activeProviderMeta && activeProviderMeta.supported_exchanges.length > 0) {
      if (!activeProviderMeta.supported_exchanges.includes(exchange)) {
        setExchange(activeProviderMeta.supported_exchanges[0]);
        setSymbol(
          activeProviderMeta.supported_exchanges[0] === "NASDAQ"
            ? "AAPL"
            : "RELIANCE"
        );
      }
    }
  }, [activeProviderMeta, exchange]);

  const handleConnect = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setFeedback(null);
    try {
      const res = await connectBroker({
        provider: selectedProvider,
        api_key: apiKey || undefined,
        api_secret: apiSecret || undefined,
        access_token: accessToken || undefined,
        use_paper_endpoint: usePaperEndpoint,
      });
      setStatus(res);
      setApiKey("");
      setApiSecret("");
      setAccessToken("");
      await refreshSession();
      setFeedback({
        type: "success",
        text: `Connected ${res.provider} and synced live balance.`,
      });
    } catch (err) {
      const msg =
        axios.isAxiosError(err) && typeof err.response?.data?.detail === "string"
          ? err.response.data.detail
          : "Broker connection failed.";
      setFeedback({ type: "error", text: msg });
    } finally {
      setBusy(false);
    }
  };

  const handleSync = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await syncBrokerBalance();
      setStatus(res);
      await refreshSession();
      setFeedback({ type: "success", text: "Synced latest broker balance." });
    } catch (err) {
      const msg =
        axios.isAxiosError(err) && typeof err.response?.data?.detail === "string"
          ? err.response.data.detail
          : "Balance sync failed.";
      setFeedback({ type: "error", text: msg });
    } finally {
      setBusy(false);
    }
  };

  const handleDisconnect = async () => {
    setBusy(true);
    setFeedback(null);
    setPreview(null);
    try {
      const res = await disconnectBroker();
      setStatus(res);
      await refreshSession();
      setFeedback({
        type: "success",
        text: "Broker disconnected and encrypted credentials wiped.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handlePreviewOrder = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setFeedback(null);
    setConfirmRealCapital(false);
    try {
      const res = await previewLiveOrder({
        symbol,
        exchange,
        side,
        order_type: orderType,
        quantity: Number(quantity),
        limit_price:
          orderType === "LIMIT" && limitPrice ? Number(limitPrice) : undefined,
        stop_price: stopPrice ? Number(stopPrice) : undefined,
      });
      setPreview(res);
    } catch (err) {
      setPreview(null);
      const msg =
        axios.isAxiosError(err) && typeof err.response?.data?.detail === "string"
          ? err.response.data.detail
          : "Live order preview blocked by risk or broker check.";
      setFeedback({ type: "error", text: msg });
    } finally {
      setBusy(false);
    }
  };

  const handleExecuteLive = async () => {
    if (!preview) return;
    setBusy(true);
    setFeedback(null);
    try {
      const res = await executeLiveOrder({
        confirmation_token: preview.confirmation_token,
        confirm_real_capital: confirmRealCapital,
      });
      setPreview(null);
      setConfirmRealCapital(false);
      setFeedback({ type: "success", text: res.message });
    } catch (err) {
      const msg =
        axios.isAxiosError(err) && typeof err.response?.data?.detail === "string"
          ? err.response.data.detail
          : "Live order dispatch failed.";
      setFeedback({ type: "error", text: msg });
    } finally {
      setBusy(false);
    }
  };

  const handleToggleKillSwitch = async () => {
    if (!riskRule) return;
    const updated = await updateRiskRules({
      kill_switch_active: !riskRule.kill_switch_active,
    });
    setRiskRule(updated);
  };

  if (!isLive) {
    return (
      <div className="max-w-3xl mx-auto rounded-2xl bg-accentBlue/10 border border-accentBlue/40 p-7 space-y-4">
        <div className="flex items-center gap-3 text-blue-100">
          <ShieldCheck className="h-6 w-6 text-accentBlue" />
          <h2 className="text-xl font-semibold">
            Account Isolation Guardrail (DEMO Mode Active)
          </h2>
        </div>
        <p className="text-sm text-slate-300 leading-relaxed">
          Live broker credentials and real-money execution are strictly isolated
          to your <strong>LIVE</strong> account. Your virtual ₹10,00,000 Demo
          Account never accesses external broker tokens.
        </p>
        {liveAccount && (
          <button
            type="button"
            onClick={() => void selectAccount(liveAccount.id)}
            className="inline-flex items-center gap-2 rounded-lg bg-accentRose hover:bg-rose-500 px-4 py-2.5 text-sm font-medium text-white"
          >
            <ShieldAlert className="h-4 w-4" />
            Switch to Isolated LIVE Broker Account
          </button>
        )}
      </div>
    );
  }

  const isConnected = status?.status === "CONNECTED";

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-white flex items-center gap-2">
            <ShieldAlert className="h-5 w-5 text-accentRose" />
            Live Broker Gateway &amp; Vault
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Connect Zerodha Kite, Upstox, or Alpaca with Fernet encryption at
            rest and mandatory 2-step execution confirmation.
          </p>
        </div>

        {riskRule && (
          <button
            type="button"
            onClick={() => void handleToggleKillSwitch()}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              riskRule.kill_switch_active
                ? "bg-accentRose text-white"
                : "bg-panel hover:bg-elevated text-slate-200 border border-borderSubtle"
            }`}
          >
            <Power className="h-3.5 w-3.5" />
            {riskRule.kill_switch_active
              ? "LIVE KILL SWITCH ENGAGED"
              : "Engage Live Kill Switch"}
          </button>
        )}
      </div>

      {feedback && (
        <div
          className={`rounded-xl border px-4 py-3 text-xs flex items-start gap-2.5 ${
            feedback.type === "success"
              ? "bg-accentEmerald/15 border-accentEmerald/30 text-emerald-200"
              : "bg-accentRose/15 border-accentRose/30 text-rose-200"
          }`}
        >
          {feedback.type === "success" ? (
            <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
          ) : (
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {/* Broker Connection Status */}
      <div className="rounded-xl bg-panel border border-borderSubtle p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs text-slate-400 uppercase tracking-wider">
            Active LIVE Broker Session
          </p>
          <div className="flex items-center gap-2.5 mt-1">
            <span className="text-lg font-semibold text-white">
              {status?.provider ?? "UNLINKED"}
            </span>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                isConnected
                  ? "bg-accentEmerald/15 text-accentEmerald"
                  : "bg-slate-800 text-slate-400"
              }`}
            >
              {status?.status ?? "DISCONNECTED"}
            </span>
          </div>
          <p className="text-xs font-mono text-slate-300 mt-1">
            Synced Cash:{" "}
            {status
              ? formatMoney(status.cash_balance, status.currency)
              : "—"}
          </p>
        </div>

        {isConnected && (
          <div className="flex gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleSync()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-elevated hover:bg-slate-800 border border-borderSubtle px-3 py-2 text-xs text-slate-200"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Sync Balance
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleDisconnect()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-accentRose/15 hover:bg-accentRose/25 border border-accentRose/30 px-3 py-2 text-xs text-rose-200"
            >
              <Link2Off className="h-3.5 w-3.5" />
              Disconnect &amp; Wipe Keys
            </button>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        {/* Connect Broker Vault Form */}
        <div className="rounded-xl bg-panel border border-borderSubtle p-5 space-y-4">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-accentCyan" />
            <h3 className="text-sm font-semibold text-white">
              Encrypted Broker Connection
            </h3>
          </div>

          <div className="grid grid-cols-3 gap-2">
            {providers.map((p) => (
              <button
                key={p.provider}
                type="button"
                onClick={() => setSelectedProvider(p.provider)}
                className={`rounded-lg border p-2.5 text-left transition ${
                  selectedProvider === p.provider
                    ? "bg-accentBlue/15 border-accentBlue text-white"
                    : "bg-canvas border-borderSubtle text-slate-300"
                }`}
              >
                <p className="text-xs font-semibold">{p.provider}</p>
                <p className="text-[10px] text-slate-400 font-mono mt-0.5">
                  {p.supported_exchanges.join("/")}
                </p>
              </button>
            ))}
          </div>

          {activeProviderMeta && (
            <p className="text-xs text-slate-400">
              {activeProviderMeta.description}
            </p>
          )}

          <form onSubmit={handleConnect} className="space-y-3">
            {activeProviderMeta?.required_fields.includes("api_key") && (
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  API Key
                </label>
                <input
                  type="password"
                  required
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="Enter broker API key"
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white font-mono"
                />
              </div>
            )}

            {activeProviderMeta?.required_fields.includes("api_secret") && (
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  API Secret
                </label>
                <input
                  type="password"
                  required
                  value={apiSecret}
                  onChange={(e) => setApiSecret(e.target.value)}
                  placeholder="Enter broker API secret"
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white font-mono"
                />
              </div>
            )}

            {activeProviderMeta?.required_fields.includes("access_token") && (
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  OAuth / Session Access Token
                </label>
                <input
                  type="password"
                  required
                  value={accessToken}
                  onChange={(e) => setAccessToken(e.target.value)}
                  placeholder="Enter daily broker access token"
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white font-mono"
                />
              </div>
            )}

            {activeProviderMeta?.supports_paper_endpoint && (
              <label className="flex items-center gap-2 text-xs text-slate-300">
                <input
                  type="checkbox"
                  checked={usePaperEndpoint}
                  onChange={(e) => setUsePaperEndpoint(e.target.checked)}
                />
                Use Alpaca Sandbox Endpoint (paper-api.alpaca.markets)
              </label>
            )}

            <button
              type="submit"
              disabled={busy}
              className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-accentBlue hover:bg-blue-600 px-4 py-2.5 text-xs font-semibold text-white disabled:opacity-50"
            >
              <Link2 className="h-3.5 w-3.5" />
              Validate &amp; Encrypt Credentials
            </button>
          </form>
        </div>

        {/* 2-Step Live Order Execution */}
        <div className="rounded-xl bg-panel border border-borderSubtle p-5 space-y-4">
          <h3 className="text-sm font-semibold text-white">
            2-Step Live Order Ticket
          </h3>

          <form onSubmit={handlePreviewOrder} className="space-y-3">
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
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white font-mono"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Exchange
                </label>
                <select
                  value={exchange}
                  onChange={(e) => setExchange(e.target.value as ExchangeCode)}
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white"
                >
                  <option value="NSE">NSE</option>
                  <option value="BSE">BSE</option>
                  <option value="NASDAQ">NASDAQ</option>
                  <option value="NYSE">NYSE</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <select
                value={side}
                onChange={(e) => setSide(e.target.value as OrderSide)}
                className="rounded-lg bg-canvas border border-borderSubtle px-2.5 py-2 text-xs text-white"
              >
                <option value="BUY">BUY</option>
                <option value="SELL">SELL</option>
              </select>
              <select
                value={orderType}
                onChange={(e) => setOrderType(e.target.value as OrderType)}
                className="rounded-lg bg-canvas border border-borderSubtle px-2.5 py-2 text-xs text-white"
              >
                <option value="MARKET">MARKET</option>
                <option value="LIMIT">LIMIT</option>
                <option value="STOP_LOSS">STOP_LOSS</option>
              </select>
              <input
                type="number"
                min="1"
                required
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
                placeholder="Qty"
                className="rounded-lg bg-canvas border border-borderSubtle px-2.5 py-2 text-xs text-white font-mono"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              {orderType === "LIMIT" && (
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  required
                  value={limitPrice}
                  onChange={(e) => setLimitPrice(e.target.value)}
                  placeholder="Limit Price"
                  className="rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white font-mono"
                />
              )}
              <input
                type="number"
                step="0.01"
                min="0.01"
                required={riskRule?.require_stop_loss || orderType === "STOP_LOSS"}
                value={stopPrice}
                onChange={(e) => setStopPrice(e.target.value)}
                placeholder="Stop-Loss Price (Required on LIVE)"
                className="rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white font-mono col-span-1"
              />
            </div>

            <button
              type="submit"
              disabled={!isConnected || busy}
              className="w-full rounded-lg bg-elevated hover:bg-slate-800 border border-borderSubtle py-2.5 text-xs font-semibold text-white disabled:opacity-40"
            >
              Step 1: Preview &amp; Verify Risk Guardrails
            </button>
          </form>

          {preview && (
            <div className="rounded-xl bg-accentRose/10 border border-accentRose/40 p-4 space-y-3">
              <p className="text-xs font-semibold text-rose-200">
                {preview.warning}
              </p>
              <div className="text-[11px] font-mono text-slate-300 space-y-1">
                <p>
                  Ref Price: {preview.reference_price} • Est. Notional:{" "}
                  {formatMoney(preview.estimated_notional, preview.currency)}
                </p>
                <p>
                  Risk Checks: PASSED • Confirmation expires in{" "}
                  {preview.expires_in_seconds}s
                </p>
              </div>
              <label className="flex items-center gap-2 text-xs text-rose-100">
                <input
                  type="checkbox"
                  checked={confirmRealCapital}
                  onChange={(e) => setConfirmRealCapital(e.target.checked)}
                />
                I confirm dispatching this real-capital order to{" "}
                {preview.broker_provider}
              </label>
              <button
                type="button"
                disabled={!confirmRealCapital || busy}
                onClick={() => void handleExecuteLive()}
                className="w-full rounded-lg bg-accentRose hover:bg-rose-500 py-2 text-xs font-semibold text-white disabled:opacity-40"
              >
                Step 2: Confirm &amp; Execute Live Order
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
