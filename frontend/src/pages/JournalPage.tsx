import { useCallback, useEffect, useState, type FormEvent } from "react";
import { BookOpen, Download, Printer, RefreshCw, Trash2 } from "lucide-react";
import { useToast } from "../context/ToastContext";
import {
  createJournalEntry,
  deleteJournalEntry,
  downloadJournalCsv,
  fetchJournal,
  syncOrdersToJournal,
} from "../services/api";
import type { ExchangeCode } from "../types/markets";
import type { TradingJournalResponse } from "../types/quant";

export function JournalPage() {
  const { notify } = useToast();
  const [data, setData] = useState<TradingJournalResponse | null>(null);

  const [symbol, setSymbol] = useState("RELIANCE");
  const [exchange, setExchange] = useState<ExchangeCode>("NSE");
  const [side, setSide] = useState<"BUY" | "SELL">("BUY");
  const [quantity, setQuantity] = useState(10);
  const [entryPrice, setEntryPrice] = useState(1250);
  const [exitPrice, setExitPrice] = useState<string>("1310");
  const [strategy, setStrategy] = useState("Trend Breakout");
  const [emotion, setEmotion] = useState("Disciplined");
  const [notes, setNotes] = useState("");

  const loadJournal = useCallback(async () => {
    try {
      const res = await fetchJournal();
      setData(res);
    } catch {
      notify("Failed to load trading journal.", "error");
    }
  }, [notify]);

  useEffect(() => {
    void loadJournal();
  }, [loadJournal]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await createJournalEntry({
        symbol,
        exchange,
        side,
        quantity,
        entry_price: entryPrice,
        exit_price: exitPrice ? Number(exitPrice) : undefined,
        strategy_tag: strategy,
        emotion_tag: emotion,
        setup_notes: notes || undefined,
      });
      setNotes("");
      notify("Trade journal entry recorded.", "success");
      await loadJournal();
    } catch {
      notify("Failed to record journal entry.", "error");
    }
  };

  const handleSync = async () => {
    try {
      const res = await syncOrdersToJournal();
      notify(`Imported ${res.imported} filled order(s) into journal.`, "success");
      await loadJournal();
    } catch {
      notify("Sync failed.", "error");
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-accentCyan" />
            Trading Journal &amp; Performance Analytics
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Audit closed setups, win rate, profit factor, risk:reward, and behavioral execution psychology.
          </p>
        </div>
        <div className="flex flex-wrap gap-2 no-print">
          <button
            type="button"
            onClick={() => void handleSync()}
            className="inline-flex items-center gap-1 rounded-lg bg-elevated border border-borderSubtle px-3 py-1.5 text-xs text-white"
          >
            <RefreshCw className="h-3.5 w-3.5 text-accentCyan" /> Sync Filled Orders
          </button>
          <button
            type="button"
            onClick={() => void downloadJournalCsv()}
            className="inline-flex items-center gap-1 rounded-lg bg-canvas border border-borderSubtle px-3 py-1.5 text-xs text-slate-200"
          >
            <Download className="h-3.5 w-3.5" /> Export CSV
          </button>
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-1 rounded-lg bg-canvas border border-borderSubtle px-3 py-1.5 text-xs text-slate-200"
          >
            <Printer className="h-3.5 w-3.5" /> Print PDF
          </button>
        </div>
      </div>

      {/* Analytics Cards */}
      {data && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 font-mono">
          {[
            { k: "Closed / Total", v: `${data.analytics.closed_trades} / ${data.analytics.total_entries}` },
            { k: "Net Realized P&L", v: data.analytics.total_realized_pnl.toLocaleString() },
            { k: "Win Rate", v: `${data.analytics.win_rate_pct}%` },
            { k: "Avg Win / Loss", v: `${data.analytics.avg_win} / ${data.analytics.avg_loss}` },
            { k: "Risk : Reward", v: `${data.analytics.risk_reward_ratio}:1` },
            { k: "Profit Factor", v: `${data.analytics.profit_factor}` },
          ].map((c) => (
            <div key={c.k} className="rounded-xl bg-panel border border-borderSubtle p-3">
              <div className="text-[11px] text-slate-400">{c.k}</div>
              <div className="text-sm font-bold text-white mt-1">{c.v}</div>
            </div>
          ))}
        </div>
      )}

      {/* New Entry Form */}
      <form
        onSubmit={handleSubmit}
        className="rounded-xl bg-panel border border-borderSubtle p-4 grid grid-cols-2 sm:grid-cols-4 gap-3 items-end no-print"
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
          <label className="block text-[11px] text-slate-400 mb-1">Exchange &amp; Side</label>
          <div className="flex gap-1.5">
            <select
              value={exchange}
              onChange={(e) => setExchange(e.target.value as ExchangeCode)}
              className="w-full rounded-lg bg-canvas border border-borderSubtle px-2 py-1.5 text-xs text-white"
            >
              <option value="NSE">NSE</option>
              <option value="NASDAQ">NASDAQ</option>
              <option value="FOREX">FOREX</option>
              <option value="CRYPTO">CRYPTO</option>
            </select>
            <select
              value={side}
              onChange={(e) => setSide(e.target.value as "BUY" | "SELL")}
              className="rounded-lg bg-canvas border border-borderSubtle px-2 py-1.5 text-xs text-white"
            >
              <option value="BUY">BUY</option>
              <option value="SELL">SELL</option>
            </select>
          </div>
        </div>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Qty &amp; Entry</label>
          <div className="flex gap-1.5">
            <input
              type="number"
              value={quantity}
              onChange={(e) => setQuantity(Number(e.target.value))}
              className="w-20 rounded-lg bg-canvas border border-borderSubtle px-2 py-1.5 text-xs font-mono text-white"
            />
            <input
              type="number"
              step="0.01"
              value={entryPrice}
              onChange={(e) => setEntryPrice(Number(e.target.value))}
              className="w-full rounded-lg bg-canvas border border-borderSubtle px-2 py-1.5 text-xs font-mono text-white"
            />
          </div>
        </div>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Exit Price (optional)</label>
          <input
            type="number"
            step="0.01"
            value={exitPrice}
            onChange={(e) => setExitPrice(e.target.value)}
            className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs font-mono text-white"
          />
        </div>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Strategy Tag</label>
          <input
            value={strategy}
            onChange={(e) => setStrategy(e.target.value)}
            className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-white"
          />
        </div>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Emotion / State</label>
          <select
            value={emotion}
            onChange={(e) => setEmotion(e.target.value)}
            className="w-full rounded-lg bg-canvas border border-borderSubtle px-2 py-1.5 text-xs text-white"
          >
            <option value="Disciplined">Disciplined</option>
            <option value="Calm">Calm</option>
            <option value="FOMO">FOMO</option>
            <option value="Hesitant">Hesitant</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Setup Notes</label>
          <input
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Thesis, stop-loss, catalyst..."
            className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-white"
          />
        </div>
        <button
          type="submit"
          className="rounded-lg bg-accentBlue px-3 py-2 text-xs font-semibold text-white"
        >
          Log Trade Entry
        </button>
      </form>

      {/* Journal Table */}
      {data && (
        <div className="rounded-xl bg-panel border border-borderSubtle p-4 overflow-x-auto">
          <table className="w-full text-xs font-mono">
            <thead>
              <tr className="text-left text-slate-400 border-b border-borderSubtle">
                <th className="py-2">Date</th>
                <th className="py-2">Asset</th>
                <th className="py-2">Side</th>
                <th className="py-2 text-right">Qty</th>
                <th className="py-2 text-right">Entry</th>
                <th className="py-2 text-right">Exit</th>
                <th className="py-2 text-right">Realized P&amp;L</th>
                <th className="py-2">Strategy / Emotion</th>
                <th className="py-2" />
              </tr>
            </thead>
            <tbody className="divide-y divide-borderSubtle/40">
              {data.entries.map((e) => (
                <tr key={e.id}>
                  <td className="py-2 text-slate-400">
                    {new Date(e.trade_date).toISOString().slice(0, 10)}
                  </td>
                  <td className="py-2 text-white">
                    {e.symbol}.{e.exchange}
                  </td>
                  <td className={e.side === "BUY" ? "text-accentEmerald" : "text-accentRose"}>
                    {e.side}
                  </td>
                  <td className="py-2 text-right">{e.quantity}</td>
                  <td className="py-2 text-right">{e.entry_price}</td>
                  <td className="py-2 text-right">{e.exit_price ?? "—"}</td>
                  <td
                    className={`py-2 text-right font-semibold ${
                      (e.realized_pnl ?? 0) >= 0 ? "text-accentEmerald" : "text-accentRose"
                    }`}
                  >
                    {e.realized_pnl !== null ? e.realized_pnl.toFixed(2) : "Open"}
                  </td>
                  <td className="py-2 font-sans text-slate-300">
                    {e.strategy_tag} • {e.emotion_tag}
                  </td>
                  <td className="py-2 text-right no-print">
                    <button
                      type="button"
                      onClick={() =>
                        deleteJournalEntry(e.id).then(() => loadJournal())
                      }
                      className="text-slate-400 hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
