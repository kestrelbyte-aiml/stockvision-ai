import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart2,
  Calendar,
  Flame,
  Globe,
  Info,
  RefreshCw,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import { SkeletonCard } from "../components/common/SkeletonCard";
import { fetchAdvancedDashboard } from "../services/api";
import type { AdvancedDashboardData, MarketQuote } from "../types/markets";
import { formatMoney } from "../utils/format";

export function DashboardPage() {
  const navigate = useNavigate();
  const [data, setData] = useState<AdvancedDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(async (force = false) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchAdvancedDashboard(force);
      setData(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load market dashboard."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard(false);
  }, [loadDashboard]);

  const openDetail = (q: { symbol: string; exchange: string }) => {
    navigate(`/stocks/${q.exchange}/${q.symbol}`);
  };

  if (loading && !data) {
    return (
      <div className="max-w-7xl mx-auto space-y-5">
        <SkeletonCard rows={2} />
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <SkeletonCard rows={3} />
          <SkeletonCard rows={3} />
          <SkeletonCard rows={3} />
          <SkeletonCard rows={3} />
        </div>
        <SkeletonCard rows={5} />
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-white flex items-center gap-2">
            <Globe className="h-5 w-5 text-accentCyan" />
            Institutional Market Intelligence Dashboard
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            {data
              ? `Source: ${data.source} (${data.is_delayed ? "Delayed / EOD exchange feed" : "Live"}) • Updated ${new Date(data.as_of_utc).toLocaleString()}`
              : "Global benchmarks, movers, unusual volume & sector rotation"}
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadDashboard(true)}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg bg-panel hover:bg-elevated border border-borderSubtle px-3 py-2 text-xs text-slate-200 transition"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh Snapshot
        </button>
      </div>

      {error && (
        <div className="rounded-xl bg-accentRose/15 border border-accentRose/40 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      {data && (
        <>
          {/* Global & Indian Benchmark Indices */}
          <section className="space-y-2.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Global &amp; Indian Market Indices
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
              {data.indices.map((idx) => {
                const up = idx.change >= 0;
                return (
                  <button
                    key={`${idx.exchange}-${idx.symbol}`}
                    type="button"
                    onClick={() => openDetail(idx)}
                    className="text-left rounded-xl bg-panel hover:bg-elevated/80 border border-borderSubtle p-3.5 transition"
                  >
                    <div className="flex items-center justify-between text-[11px] text-slate-400 font-mono">
                      <span>{idx.symbol}</span>
                      <span className="text-[10px]">{idx.market_status}</span>
                    </div>
                    <div className="text-base font-bold font-mono text-white tabular-nums mt-1">
                      {idx.last_price.toLocaleString(undefined, {
                        maximumFractionDigits: 2,
                      })}
                    </div>
                    <div
                      className={`text-xs font-mono mt-0.5 flex items-center gap-1 ${
                        up ? "text-accentEmerald" : "text-accentRose"
                      }`}
                    >
                      {up ? (
                        <TrendingUp className="h-3 w-3" />
                      ) : (
                        <TrendingDown className="h-3 w-3" />
                      )}
                      {up ? "+" : ""}
                      {idx.change.toFixed(2)} ({up ? "+" : ""}
                      {idx.change_percent.toFixed(2)}%)
                    </div>
                  </button>
                );
              })}
            </div>
          </section>

          {/* Supported Cryptocurrencies */}
          {data.crypto.length > 0 && (
            <section className="space-y-2.5">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Digital Assets (24/7 Verified Feeds)
              </h3>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                {data.crypto.map((c) => {
                  const up = c.change >= 0;
                  return (
                    <button
                      key={c.symbol}
                      type="button"
                      onClick={() => openDetail(c)}
                      className="text-left rounded-xl bg-panel hover:bg-elevated border border-borderSubtle p-3.5 transition"
                    >
                      <div className="flex items-center justify-between text-[11px] font-mono text-slate-400">
                        <span>{c.symbol}</span>
                        <span className="text-accentEmerald">24/7 OPEN</span>
                      </div>
                      <div className="text-base font-bold font-mono text-white tabular-nums mt-1">
                        {formatMoney(c.last_price, c.currency)}
                      </div>
                      <div
                        className={`text-xs font-mono mt-0.5 ${
                          up ? "text-accentEmerald" : "text-accentRose"
                        }`}
                      >
                        {up ? "+" : ""}
                        {c.change_percent.toFixed(2)}%
                      </div>
                    </button>
                  );
                })}
              </div>
            </section>
          )}

          {/* Gainers / Losers / Most Active */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <MoverTable
              title="Top Gainers"
              icon={<TrendingUp className="h-4 w-4 text-accentEmerald" />}
              items={data.top_gainers}
              onSelect={openDetail}
            />
            <MoverTable
              title="Top Losers"
              icon={<TrendingDown className="h-4 w-4 text-accentRose" />}
              items={data.top_losers}
              onSelect={openDetail}
            />
            <MoverTable
              title="Most Active by Volume"
              icon={<Activity className="h-4 w-4 text-accentCyan" />}
              items={data.most_active}
              showVolume
              onSelect={openDetail}
            />
          </div>

          {/* Unusual Volume Detector & Sector Rotation */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <Flame className="h-4 w-4 text-accentAmber" />
                Unusual Volume Radar (&ge; 1.35x 20D Avg)
              </h3>
              {data.unusual_volume.length === 0 ? (
                <p className="text-xs text-slate-400 py-4">
                  No tracked equities are currently trading significantly above their 20-day volume baseline.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="text-left text-slate-400 border-b border-borderSubtle">
                        <th className="py-2">Ticker</th>
                        <th className="py-2 text-right">Price</th>
                        <th className="py-2 text-right">Chg %</th>
                        <th className="py-2 text-right">Rel Vol</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-borderSubtle/50 font-mono">
                      {data.unusual_volume.map((u) => (
                        <tr
                          key={`${u.exchange}-${u.symbol}`}
                          onClick={() => openDetail(u)}
                          className="hover:bg-elevated/50 cursor-pointer"
                        >
                          <td className="py-2 font-semibold text-white">
                            {u.symbol}{" "}
                            <span className="text-[10px] text-slate-400">
                              {u.exchange}
                            </span>
                          </td>
                          <td className="py-2 text-right tabular-nums">
                            {formatMoney(u.last_price, u.currency)}
                          </td>
                          <td
                            className={`py-2 text-right tabular-nums ${
                              u.change_percent >= 0
                                ? "text-accentEmerald"
                                : "text-accentRose"
                            }`}
                          >
                            {u.change_percent >= 0 ? "+" : ""}
                            {u.change_percent.toFixed(2)}%
                          </td>
                          <td className="py-2 text-right font-semibold text-accentAmber">
                            {u.volume_ratio.toFixed(2)}x
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <BarChart2 className="h-4 w-4 text-accentBlue" />
                Sector Performance &amp; Rotation (1D / 5D / 20D)
              </h3>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-slate-400 border-b border-borderSubtle">
                      <th className="py-2">Sector</th>
                      <th className="py-2 text-right">1D Avg</th>
                      <th className="py-2 text-right">5D Avg</th>
                      <th className="py-2 text-right">20D Avg</th>
                      <th className="py-2 text-right">Leader</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-borderSubtle/50 font-mono">
                    {data.sectors.map((s) => (
                      <tr key={s.sector}>
                        <td className="py-2 font-sans text-slate-200 font-medium">
                          {s.sector} ({s.stock_count})
                        </td>
                        <td
                          className={`py-2 text-right ${
                            s.avg_change_pct >= 0
                              ? "text-accentEmerald"
                              : "text-accentRose"
                          }`}
                        >
                          {s.avg_change_pct >= 0 ? "+" : ""}
                          {s.avg_change_pct.toFixed(2)}%
                        </td>
                        <td className="py-2 text-right text-slate-300">
                          {s.avg_5d_return_pct !== null
                            ? `${s.avg_5d_return_pct >= 0 ? "+" : ""}${s.avg_5d_return_pct.toFixed(2)}%`
                            : "—"}
                        </td>
                        <td className="py-2 text-right text-slate-300">
                          {s.avg_20d_return_pct !== null
                            ? `${s.avg_20d_return_pct >= 0 ? "+" : ""}${s.avg_20d_return_pct.toFixed(2)}%`
                            : "—"}
                        </td>
                        <td className="py-2 text-right text-accentCyan">
                          {s.leader_symbol}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          {/* Market Heatmap */}
          <section className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">
                Global Cross-Market Heatmap
              </h3>
              <span className="text-[11px] text-slate-400">
                Click any tile to inspect Stock Detail &amp; DNA
              </span>
            </div>
            <div className="grid grid-cols-3 sm:grid-cols-5 md:grid-cols-8 gap-2">
              {data.heatmap.map((tile) => {
                const pct = tile.change_percent;
                const bgClass =
                  pct >= 2
                    ? "bg-emerald-500/30 border-emerald-400/50"
                    : pct > 0
                      ? "bg-emerald-500/15 border-emerald-500/30"
                      : pct <= -2
                        ? "bg-rose-500/30 border-rose-400/50"
                        : pct < 0
                          ? "bg-rose-500/15 border-rose-500/30"
                          : "bg-elevated border-borderSubtle";
                return (
                  <button
                    key={`${tile.exchange}-${tile.symbol}`}
                    type="button"
                    onClick={() => openDetail(tile)}
                    className={`rounded-lg border p-2 text-left transition hover:scale-[1.02] ${bgClass}`}
                  >
                    <div className="text-[11px] font-mono font-bold text-white truncate">
                      {tile.symbol}
                    </div>
                    <div className="text-[10px] text-slate-300 truncate">
                      {tile.exchange}
                    </div>
                    <div
                      className={`text-xs font-mono font-semibold mt-1 ${
                        pct >= 0 ? "text-emerald-300" : "text-rose-300"
                      }`}
                    >
                      {pct >= 0 ? "+" : ""}
                      {pct.toFixed(2)}%
                    </div>
                  </button>
                );
              })}
            </div>
          </section>

          {/* Earnings Calendar, IPO Centre & FII/DII */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <Calendar className="h-4 w-4 text-accentCyan" />
                Earnings Calendar
              </h3>
              {data.earnings_calendar.length === 0 ? (
                <p className="text-xs text-slate-400">
                  Upstream calendar events temporarily unavailable from Yahoo quoteSummary for tracked symbols.
                </p>
              ) : (
                <div className="space-y-2 text-xs">
                  {data.earnings_calendar.map((ev) => (
                    <div
                      key={`${ev.exchange}-${ev.symbol}`}
                      onClick={() => openDetail(ev)}
                      className="flex items-center justify-between rounded-lg bg-canvas border border-borderSubtle p-2.5 cursor-pointer hover:bg-elevated"
                    >
                      <div>
                        <div className="font-mono font-semibold text-white">
                          {ev.symbol} ({ev.exchange})
                        </div>
                        <div className="text-[11px] text-slate-400">
                          Est EPS: {ev.eps_estimate ?? "N/A"}
                        </div>
                      </div>
                      <span className="font-mono text-accentAmber">
                        {ev.earnings_date}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {[
              { title: "FII / DII Activity", block: data.fii_dii_activity },
              { title: "IPO Centre", block: data.ipo_centre },
            ].map(({ title, block }) => (
              <div
                key={title}
                className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3"
              >
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-white">{title}</h3>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-mono ${
                      block.available
                        ? "bg-accentEmerald/20 text-accentEmerald"
                        : "bg-accentAmber/20 text-accentAmber"
                    }`}
                  >
                    {block.status}
                  </span>
                </div>
                {!block.available ? (
                  <div className="rounded-lg bg-canvas border border-borderSubtle p-3 text-xs text-slate-300 flex items-start gap-2">
                    <Info className="h-4 w-4 text-accentAmber shrink-0 mt-0.5" />
                    <div>
                      <div className="font-medium text-white mb-1">
                        {block.source}
                      </div>
                      <p className="text-slate-400 leading-relaxed">
                        {block.message}
                      </p>
                    </div>
                  </div>
                ) : block.items.length === 0 ? (
                  <p className="text-xs text-slate-400">
                    No active items returned right now.
                  </p>
                ) : (
                  <div className="overflow-x-auto max-h-56">
                    <table className="w-full text-[11px] font-mono">
                      <thead>
                        <tr className="text-left text-slate-400 border-b border-borderSubtle">
                          {Object.keys(block.items[0])
                            .slice(0, 4)
                            .map((col) => (
                              <th key={col} className="py-1.5 pr-2 capitalize">
                                {col}
                              </th>
                            ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-borderSubtle/40">
                        {block.items.slice(0, 6).map((row, idx) => (
                          <tr key={idx}>
                            {Object.keys(block.items[0])
                              .slice(0, 4)
                              .map((col) => (
                                <td
                                  key={col}
                                  className="py-1.5 pr-2 text-slate-200 truncate max-w-[120px]"
                                >
                                  {String(row[col] ?? "—")}
                                </td>
                              ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function MoverTable({
  title,
  icon,
  items,
  showVolume = false,
  onSelect,
}: {
  title: string;
  icon: React.ReactNode;
  items: MarketQuote[];
  showVolume?: boolean;
  onSelect: (q: MarketQuote) => void;
}) {
  return (
    <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-2.5">
      <h3 className="text-sm font-semibold text-white flex items-center gap-2">
        {icon}
        {title}
      </h3>
      <div className="divide-y divide-borderSubtle/50 text-xs">
        {items.slice(0, 6).map((q) => {
          const up = q.change >= 0;
          return (
            <button
              key={`${q.exchange}-${q.symbol}`}
              type="button"
              onClick={() => onSelect(q)}
              className="w-full py-2 flex items-center justify-between hover:bg-elevated/50 px-1 rounded text-left"
            >
              <div>
                <div className="font-mono font-semibold text-white">
                  {q.symbol}{" "}
                  <span className="text-[10px] text-slate-400">{q.exchange}</span>
                </div>
                <div className="text-[11px] text-slate-400 truncate max-w-[150px]">
                  {q.name}
                </div>
              </div>
              <div className="text-right font-mono tabular-nums">
                <div className="text-white">
                  {formatMoney(q.last_price, q.currency)}
                </div>
                {showVolume ? (
                  <div className="text-[11px] text-accentCyan">
                    Vol {(q.volume ?? 0).toLocaleString()}
                  </div>
                ) : (
                  <div
                    className={`text-[11px] ${
                      up ? "text-accentEmerald" : "text-accentRose"
                    }`}
                  >
                    {up ? "+" : ""}
                    {q.change_percent.toFixed(2)}%
                  </div>
                )}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
