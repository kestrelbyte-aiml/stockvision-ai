import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Bell, CheckCircle2, Pause, Play, RefreshCw, Trash2 } from "lucide-react";
import { useToast } from "../context/ToastContext";
import {
  createAlert,
  deleteAlert,
  evaluateAlertsNow,
  fetchAlerts,
  toggleAlert,
} from "../services/api";
import type { ExchangeCode } from "../types/markets";
import type { PriceAlertItem } from "../types/quant";

export function AlertsPage() {
  const { notify } = useToast();
  const [alerts, setAlerts] = useState<PriceAlertItem[]>([]);
  const [symbol, setSymbol] = useState("RELIANCE");
  const [exchange, setExchange] = useState<ExchangeCode>("NSE");
  const [condition, setCondition] = useState("PRICE_ABOVE");
  const [threshold, setThreshold] = useState(1300);
  const [note, setNote] = useState("");
  const [checking, setChecking] = useState(false);

  const loadAlerts = useCallback(async () => {
    try {
      setAlerts(await fetchAlerts());
    } catch {
      notify("Failed to load alerts.", "error");
    }
  }, [notify]);

  useEffect(() => {
    void loadAlerts();
  }, [loadAlerts]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await createAlert({
        symbol,
        exchange,
        condition_type: condition,
        threshold_value: threshold,
        note: note || undefined,
      });
      setNote("");
      notify(`Created ${condition} alert for ${symbol}.`, "success");
      await loadAlerts();
    } catch {
      notify("Could not create alert.", "error");
    }
  };

  const handleEvaluate = async () => {
    setChecking(true);
    try {
      const res = await evaluateAlertsNow();
      notify(
        res.triggered_count > 0
          ? `${res.triggered_count} alert(s) triggered & added to Notification Centre.`
          : `Evaluated ${res.checked} alert(s): none triggered.`,
        res.triggered_count > 0 ? "info" : "success"
      );
      await loadAlerts();
    } catch {
      notify("Evaluation failed.", "error");
    } finally {
      setChecking(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
            <Bell className="h-5 w-5 text-accentCyan" />
            Smart Market, Indicator &amp; AI Alerts
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Monitor price breakouts, % daily surges, RSI extremes, and ML forecast targets against verified live feeds.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleEvaluate()}
          disabled={checking}
          className="inline-flex items-center gap-1.5 rounded-lg bg-accentBlue px-3.5 py-2 text-xs font-semibold text-white"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${checking ? "animate-spin" : ""}`} />
          Evaluate Active Alerts
        </button>
      </div>

      <form
        onSubmit={handleCreate}
        className="rounded-xl bg-panel border border-borderSubtle p-4 grid grid-cols-2 sm:grid-cols-5 gap-3 items-end"
      >
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Symbol</label>
          <input
            required
            value={symbol}
            onChange={(e) => setSymbol(e.target.value.toUpperCase())}
            className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs font-mono text-white"
          />
        </div>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Exchange</label>
          <select
            value={exchange}
            onChange={(e) => setExchange(e.target.value as ExchangeCode)}
            className="w-full rounded-lg bg-canvas border border-borderSubtle px-2 py-1.5 text-xs text-white"
          >
            <option value="NSE">NSE</option>
            <option value="NASDAQ">NASDAQ</option>
            <option value="INDEX">INDEX</option>
            <option value="CRYPTO">CRYPTO</option>
            <option value="FOREX">FOREX</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Condition</label>
          <select
            value={condition}
            onChange={(e) => setCondition(e.target.value)}
            className="w-full rounded-lg bg-canvas border border-borderSubtle px-2 py-1.5 text-xs text-white"
          >
            <option value="PRICE_ABOVE">Price &ge;</option>
            <option value="PRICE_BELOW">Price &le;</option>
            <option value="PCT_CHANGE_ABOVE">Abs % Change &ge;</option>
            <option value="RSI_OVERSOLD">RSI-14 Oversold &le;</option>
            <option value="RSI_OVERBOUGHT">RSI-14 Overbought &ge;</option>
            <option value="AI_BULLISH">AI Forecast Upside % &ge;</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Threshold</label>
          <input
            type="number"
            step="0.01"
            value={threshold}
            onChange={(e) => setThreshold(Number(e.target.value))}
            className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs font-mono text-white"
          />
        </div>
        <button
          type="submit"
          className="rounded-lg bg-accentEmerald hover:bg-emerald-600 px-3 py-2 text-xs font-semibold text-white"
        >
          Add Alert Rule
        </button>
      </form>

      <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-2">
        {alerts.length === 0 ? (
          <p className="text-xs text-slate-400 py-4 text-center">
            No alerts configured yet.
          </p>
        ) : (
          alerts.map((a) => (
            <div
              key={a.id}
              className="rounded-lg bg-canvas border border-borderSubtle p-3 flex flex-wrap items-center justify-between gap-3 text-xs"
            >
              <div>
                <span className="font-mono font-bold text-white">
                  {a.symbol}.{a.exchange}
                </span>{" "}
                <span className="text-accentCyan font-mono">{a.condition_type}</span>{" "}
                <span className="font-mono text-slate-200">{a.threshold_value}</span>
                {a.note && (
                  <span className="text-slate-400 ml-2">— {a.note}</span>
                )}
              </div>
              <div className="flex items-center gap-2 font-mono">
                <span className="text-[11px] text-slate-400 flex items-center gap-1">
                  <CheckCircle2 className="h-3 w-3 text-accentEmerald" />
                  Triggered {a.triggered_count}x
                </span>
                <button
                  type="button"
                  onClick={() => toggleAlert(a.id).then(() => loadAlerts())}
                  className="rounded bg-panel border border-borderSubtle px-2 py-1 text-[11px] text-slate-200 inline-flex items-center gap-1"
                >
                  {a.is_active ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
                  {a.is_active ? "Active" : "Paused"}
                </button>
                <button
                  type="button"
                  onClick={() => deleteAlert(a.id).then(() => loadAlerts())}
                  className="text-slate-400 hover:text-rose-400 p-1"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
