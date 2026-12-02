import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ColorType,
  createChart,
  type UTCTimestamp,
} from "lightweight-charts";
import { GitCompare, Plus, Trash2 } from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { compareStocks } from "../services/api";
import type { ExchangeCode, StockComparisonResponse } from "../types/markets";
import { formatMoney } from "../utils/format";

const COLORS = ["#3B82F6", "#10B981", "#F59E0B", "#EC4899"];

export function CompareStocksPage() {
  const navigate = useNavigate();
  const { theme } = useTheme();
  const chartRef = useRef<HTMLDivElement | null>(null);

  const [selected, setSelected] = useState<{ symbol: string; exchange: ExchangeCode }[]>([
    { symbol: "RELIANCE", exchange: "NSE" },
    { symbol: "TCS", exchange: "NSE" },
    { symbol: "HDFCBANK", exchange: "NSE" },
  ]);
  const [newSym, setNewSym] = useState("INFY");
  const [newEx, setNewEx] = useState<ExchangeCode>("NSE");
  const [period, setPeriod] = useState("6mo");
  const [data, setData] = useState<StockComparisonResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runCompare = async () => {
    if (selected.length === 0) return;
    setLoading(true);
    setError(null);
    try {
      const token = selected.map((s) => `${s.symbol}:${s.exchange}`).join(",");
      const res = await compareStocks(token, period);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void runCompare();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [period]);

  useEffect(() => {
    const el = chartRef.current;
    if (!el || !data || data.items.length === 0) return;

    const isLight = theme === "light";
    const chart = createChart(el, {
      layout: {
        background: { type: ColorType.Solid, color: isLight ? "#FFFFFF" : "#0E1525" },
        textColor: isLight ? "#334155" : "#94A3B8",
      },
      grid: {
        vertLines: { color: isLight ? "#E2E8F0" : "#1E293B" },
        horzLines: { color: isLight ? "#E2E8F0" : "#1E293B" },
      },
      width: el.clientWidth,
      height: 360,
    });

    data.items.forEach((item, idx) => {
      const s = chart.addLineSeries({
        color: COLORS[idx % COLORS.length],
        lineWidth: 2,
        title: `${item.quote.symbol} (${item.quote.exchange})`,
      });
      s.setData(
        item.normalized_series
          .filter((p): p is { time: number; value: number } => p.value !== null)
          .map((p) => ({ time: p.time as UTCTimestamp, value: p.value }))
      );
    });
    chart.timeScale().fitContent();

    const obs = new ResizeObserver((entries) => {
      for (const e of entries) chart.applyOptions({ width: e.contentRect.width });
    });
    obs.observe(el);
    return () => {
      obs.disconnect();
      chart.remove();
    };
  }, [data, theme]);

  const addSymbol = () => {
    if (selected.length >= 4 || !newSym.trim()) return;
    const clean = newSym.trim().toUpperCase();
    if (!selected.some((s) => s.symbol === clean && s.exchange === newEx)) {
      setSelected([...selected, { symbol: clean, exchange: newEx }]);
    }
    setNewSym("");
  };

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div>
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <GitCompare className="h-5 w-5 text-accentCyan" />
          Multi-Stock Performance &amp; Fundamental Comparator
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Compare up to 4 instruments simultaneously indexed to Base 100 at period start.
        </p>
      </div>

      <div className="rounded-xl bg-panel border border-borderSubtle p-4 flex flex-wrap items-center gap-3">
        <div className="flex flex-wrap gap-2 flex-1">
          {selected.map((s, idx) => (
            <span
              key={`${s.exchange}-${s.symbol}`}
              className="inline-flex items-center gap-1.5 rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1 text-xs font-mono"
            >
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: COLORS[idx % COLORS.length] }}
              />
              {s.symbol}.{s.exchange}
              {selected.length > 1 && (
                <button
                  type="button"
                  onClick={() =>
                    setSelected(selected.filter((_, i) => i !== idx))
                  }
                  className="text-slate-400 hover:text-rose-400"
                >
                  <Trash2 className="h-3 w-3" />
                </button>
              )}
            </span>
          ))}
        </div>

        {selected.length < 4 && (
          <div className="flex items-center gap-1.5">
            <input
              type="text"
              value={newSym}
              onChange={(e) => setNewSym(e.target.value.toUpperCase())}
              placeholder="Ticker"
              className="w-28 rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs font-mono text-white"
            />
            <select
              value={newEx}
              onChange={(e) => setNewEx(e.target.value as ExchangeCode)}
              className="rounded-lg bg-canvas border border-borderSubtle px-2 py-1.5 text-xs text-white"
            >
              <option value="NSE">NSE</option>
              <option value="BSE">BSE</option>
              <option value="NASDAQ">NASDAQ</option>
              <option value="NYSE">NYSE</option>
              <option value="INDEX">INDEX</option>
              <option value="CRYPTO">CRYPTO</option>
              <option value="FOREX">FOREX</option>
            </select>
            <button
              type="button"
              onClick={addSymbol}
              className="inline-flex items-center gap-1 rounded-lg bg-elevated border border-borderSubtle px-2.5 py-1.5 text-xs text-white"
            >
              <Plus className="h-3.5 w-3.5" /> Add
            </button>
          </div>
        )}

        <select
          value={period}
          onChange={(e) => setPeriod(e.target.value)}
          className="rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-white"
        >
          {["1mo", "3mo", "6mo", "1y", "2y"].map((p) => (
            <option key={p} value={p}>
              {p}
            </option>
          ))}
        </select>

        <button
          type="button"
          onClick={() => void runCompare()}
          disabled={loading}
          className="rounded-lg bg-accentBlue hover:bg-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white"
        >
          {loading ? "Comparing..." : "Compare Now"}
        </button>
      </div>

      {error && (
        <div className="rounded-xl bg-accentRose/15 border border-accentRose/40 p-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div
        ref={chartRef}
        className="w-full rounded-xl overflow-hidden border border-borderSubtle bg-panel"
      />

      {data && (
        <div className="rounded-xl bg-panel border border-borderSubtle p-4 overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-slate-400 border-b border-borderSubtle">
                <th className="py-2">Instrument</th>
                <th className="py-2 text-right">Last Price</th>
                <th className="py-2 text-right">1D Chg %</th>
                <th className="py-2 text-right">1M Return</th>
                <th className="py-2 text-right">3M Return</th>
                <th className="py-2 text-right">Ann. Vol</th>
                <th className="py-2 text-right">Trailing P/E</th>
                <th className="py-2 text-right">ROE</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderSubtle/50 font-mono">
              {data.items.map((item, idx) => (
                <tr
                  key={`${item.quote.exchange}-${item.quote.symbol}`}
                  onClick={() =>
                    navigate(`/stocks/${item.quote.exchange}/${item.quote.symbol}`)
                  }
                  className="hover:bg-elevated/40 cursor-pointer"
                >
                  <td className="py-2.5 font-semibold text-white flex items-center gap-2">
                    <span
                      className="h-2.5 w-2.5 rounded-full"
                      style={{ backgroundColor: COLORS[idx % COLORS.length] }}
                    />
                    {item.quote.symbol}.{item.quote.exchange}
                  </td>
                  <td className="py-2.5 text-right">
                    {formatMoney(item.quote.last_price, item.quote.currency)}
                  </td>
                  <td
                    className={`py-2.5 text-right ${
                      item.quote.change_percent >= 0
                        ? "text-accentEmerald"
                        : "text-accentRose"
                    }`}
                  >
                    {item.quote.change_percent >= 0 ? "+" : ""}
                    {item.quote.change_percent.toFixed(2)}%
                  </td>
                  <td className="py-2.5 text-right">
                    {item.return_1m_pct !== null ? `${item.return_1m_pct}%` : "—"}
                  </td>
                  <td className="py-2.5 text-right">
                    {item.return_3m_pct !== null ? `${item.return_3m_pct}%` : "—"}
                  </td>
                  <td className="py-2.5 text-right">
                    {item.annualized_volatility_pct !== null
                      ? `${item.annualized_volatility_pct}%`
                      : "—"}
                  </td>
                  <td className="py-2.5 text-right">
                    {item.fundamentals.trailing_pe?.toFixed(2) ?? "—"}
                  </td>
                  <td className="py-2.5 text-right">
                    {item.fundamentals.roe
                      ? `${(item.fundamentals.roe * 100).toFixed(1)}%`
                      : "—"}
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
