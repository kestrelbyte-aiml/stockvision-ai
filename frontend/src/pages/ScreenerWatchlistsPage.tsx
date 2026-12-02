import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import {
  BarChart3,
  Filter,
  Plus,
  RefreshCw,
  Search,
  Star,
  Trash2,
} from "lucide-react";
import {
  addWatchlistItem,
  createWatchlist,
  fetchScreenerAdvanced,
  fetchWatchlists,
  removeWatchlistItem,
  searchMarketInstruments,
} from "../services/api";
import type { ExchangeCode, InstrumentSearchResult } from "../types/markets";
import type { ScreenerResponse, Watchlist } from "../types/phase4";
import { formatMoney } from "../utils/format";

export function ScreenerWatchlistsPage() {
  const navigate = useNavigate();

  // Watchlist State
  const [watchlists, setWatchlists] = useState<Watchlist[]>([]);
  const [selectedWatchlistId, setSelectedWatchlistId] = useState<string>("");
  const [newWatchlistName, setNewWatchlistName] = useState<string>("");
  const [wlSearch, setWlSearch] = useState<string>("");
  const [wlSuggestions, setWlSuggestions] = useState<InstrumentSearchResult[]>([]);
  const [loadingWl, setLoadingWl] = useState<boolean>(true);
  const [wlNotice, setWlNotice] = useState<string | null>(null);

  // Screener State
  const [region, setRegion] = useState<string>("ALL");
  const [exchange, setExchange] = useState<ExchangeCode | "ALL">("ALL");
  const [sector, setSector] = useState<string>("ALL");
  const [searchFilter, setSearchFilter] = useState<string>("");
  const [sortBy, setSortBy] = useState<string>("abs_change");
  const [trend, setTrend] = useState<string>("ALL");
  const [rsiFilter, setRsiFilter] = useState<string>("ALL");
  const [screener, setScreener] = useState<ScreenerResponse | null>(null);
  const [loadingScreener, setLoadingScreener] = useState<boolean>(true);
  const [screenerError, setScreenerError] = useState<string | null>(null);

  const activeWatchlist =
    watchlists.find((w) => w.id === selectedWatchlistId) ?? watchlists[0] ?? null;

  const loadWatchlists = useCallback(async () => {
    setLoadingWl(true);
    try {
      const data = await fetchWatchlists(true);
      setWatchlists(data);
      setSelectedWatchlistId((prev) =>
        prev && data.some((w) => w.id === prev) ? prev : data[0]?.id ?? ""
      );
    } finally {
      setLoadingWl(false);
    }
  }, []);

  const executeScreener = useCallback(async () => {
    setLoadingScreener(true);
    setScreenerError(null);
    let minRsi: number | undefined;
    let maxRsi: number | undefined;
    if (rsiFilter === "OVERSOLD") maxRsi = 35;
    if (rsiFilter === "MOMENTUM") {
      minRsi = 50;
      maxRsi = 70;
    }
    if (rsiFilter === "OVERBOUGHT") minRsi = 70;

    try {
      const res = await fetchScreenerAdvanced({
        region,
        exchange: exchange === "ALL" ? undefined : exchange,
        sector: sector === "ALL" ? undefined : sector,
        search: searchFilter.trim() || undefined,
        sort_by: sortBy,
        trend,
        min_rsi: minRsi,
        max_rsi: maxRsi,
      });
      setScreener(res);
    } catch (err) {
      setScreenerError(
        err instanceof Error ? err.message : "Failed to run stock screener."
      );
    } finally {
      setLoadingScreener(false);
    }
  }, [region, exchange, sector, searchFilter, sortBy, trend, rsiFilter]);

  useEffect(() => {
    void loadWatchlists();
  }, [loadWatchlists]);

  useEffect(() => {
    void executeScreener();
  }, [executeScreener]);

  useEffect(() => {
    if (!wlSearch.trim()) {
      setWlSuggestions([]);
      return;
    }
    const timer = window.setTimeout(() => {
      searchMarketInstruments(wlSearch)
        .then((res) => setWlSuggestions(res.slice(0, 8)))
        .catch(() => setWlSuggestions([]));
    }, 180);
    return () => window.clearTimeout(timer);
  }, [wlSearch]);

  const handleCreateWatchlist = async (e: FormEvent) => {
    e.preventDefault();
    if (!newWatchlistName.trim()) return;
    setWlNotice(null);
    const created = await createWatchlist(newWatchlistName.trim());
    setWatchlists((prev) => [...prev, created]);
    setSelectedWatchlistId(created.id);
    setNewWatchlistName("");
  };

  const handleAddToWatchlist = async (symbol: string, ex: ExchangeCode) => {
    if (!activeWatchlist) return;
    setWlNotice(null);
    try {
      const updated = await addWatchlistItem(activeWatchlist.id, symbol, ex);
      setWatchlists((prev) =>
        prev.map((w) => (w.id === updated.id ? updated : w))
      );
      setWlSearch("");
      setWlSuggestions([]);
    } catch (err) {
      if (axios.isAxiosError(err) && typeof err.response?.data?.detail === "string") {
        setWlNotice(err.response.data.detail);
      } else {
        setWlNotice("Could not add symbol to watchlist.");
      }
    }
  };

  const handleRemoveFromWatchlist = async (itemId: string) => {
    if (!activeWatchlist) return;
    const updated = await removeWatchlistItem(activeWatchlist.id, itemId);
    setWatchlists((prev) =>
      prev.map((w) => (w.id === updated.id ? updated : w))
    );
  };

  const openChart = (symbol: string, ex: ExchangeCode) => {
    navigate(`/markets?symbol=${encodeURIComponent(symbol)}&exchange=${ex}`);
  };

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      {/* Watchlist Section */}
      <div className="rounded-xl bg-panel border border-borderSubtle p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-white flex items-center gap-2">
              <Star className="h-4 w-4 text-accentAmber" />
              Watchlists
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Track Indian (NSE/BSE) &amp; International (NASDAQ/NYSE) tickers with
              verified quotes.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={activeWatchlist?.id ?? ""}
              onChange={(e) => setSelectedWatchlistId(e.target.value)}
              className="rounded-lg bg-canvas border border-borderSubtle px-3 py-1.5 text-xs text-white focus:outline-none focus:border-accentBlue"
            >
              {watchlists.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name} ({w.items.length})
                </option>
              ))}
            </select>

            <form onSubmit={handleCreateWatchlist} className="flex items-center gap-1.5">
              <input
                type="text"
                value={newWatchlistName}
                onChange={(e) => setNewWatchlistName(e.target.value)}
                placeholder="New watchlist..."
                className="rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-white placeholder-slate-500 w-36 focus:outline-none focus:border-accentBlue"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1 rounded-lg bg-elevated hover:bg-slate-800 border border-borderSubtle px-2.5 py-1.5 text-xs text-slate-200"
              >
                <Plus className="h-3.5 w-3.5" />
                Create
              </button>
            </form>

            <button
              type="button"
              onClick={() => void loadWatchlists()}
              disabled={loadingWl}
              className="inline-flex items-center gap-1 rounded-lg bg-elevated hover:bg-slate-800 border border-borderSubtle px-2.5 py-1.5 text-xs text-slate-200 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loadingWl ? "animate-spin" : ""}`} />
            </button>
          </div>
        </div>

        {/* Add Symbol Search */}
        <div className="relative max-w-md">
          <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={wlSearch}
            onChange={(e) => setWlSearch(e.target.value)}
            placeholder="Add symbol to active watchlist (e.g. RELIANCE, AAPL)..."
            className="w-full rounded-lg bg-canvas border border-borderSubtle pl-8 pr-3 py-1.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-accentBlue"
          />
          {wlSuggestions.length > 0 && (
            <div className="absolute z-20 mt-1 w-full rounded-xl bg-elevated border border-borderSubtle shadow-xl divide-y divide-borderSubtle max-h-56 overflow-y-auto">
              {wlSuggestions.map((s) => (
                <button
                  key={`${s.exchange}-${s.symbol}`}
                  type="button"
                  onClick={() => void handleAddToWatchlist(s.symbol, s.exchange)}
                  className="w-full px-3 py-2 text-left hover:bg-slate-800 flex items-center justify-between text-xs"
                >
                  <span>
                    <strong className="text-white">{s.symbol}</strong>{" "}
                    <span className="text-slate-400">— {s.name}</span>
                  </span>
                  <span className="font-mono text-[10px] text-accentCyan">
                    + {s.exchange}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>

        {wlNotice && (
          <p className="text-xs text-amber-300 bg-accentAmber/10 border border-accentAmber/30 rounded-lg px-3 py-2">
            {wlNotice}
          </p>
        )}

        {activeWatchlist && activeWatchlist.items.length === 0 ? (
          <div className="rounded-lg border border-dashed border-borderSubtle p-6 text-center text-xs text-slate-400">
            This watchlist is empty. Search above or click{" "}
            <strong className="text-slate-200">+ Watch</strong> on any stock in the
            screener below.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-elevated/60 text-slate-400 uppercase text-[11px]">
                <tr>
                  <th className="px-4 py-2.5">Symbol</th>
                  <th className="px-4 py-2.5">Exchange</th>
                  <th className="px-4 py-2.5 text-right">Last Price</th>
                  <th className="px-4 py-2.5 text-right">Change %</th>
                  <th className="px-4 py-2.5 text-right">Source</th>
                  <th className="px-4 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle">
                {(activeWatchlist?.items ?? []).map((item) => {
                  const pct = item.quote?.change_percent ?? 0;
                  return (
                    <tr key={item.id} className="hover:bg-elevated/30">
                      <td className="px-4 py-2.5">
                        <p className="font-semibold text-white">{item.symbol}</p>
                        <p className="text-[11px] text-slate-400">{item.name}</p>
                      </td>
                      <td className="px-4 py-2.5 font-mono text-accentCyan">
                        {item.exchange}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono tabular-nums text-white">
                        {item.quote
                          ? formatMoney(item.quote.last_price, item.currency)
                          : "Unavailable"}
                      </td>
                      <td
                        className={`px-4 py-2.5 text-right font-mono tabular-nums ${
                          item.quote
                            ? pct >= 0
                              ? "text-accentEmerald"
                              : "text-accentRose"
                            : "text-slate-500"
                        }`}
                      >
                        {item.quote
                          ? `${pct >= 0 ? "+" : ""}${pct.toFixed(2)}%`
                          : "—"}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-[11px] text-slate-400">
                        {item.quote ? `${item.quote.source}` : "Unavailable"}
                      </td>
                      <td className="px-4 py-2.5 text-right space-x-2">
                        <button
                          type="button"
                          onClick={() => openChart(item.symbol, item.exchange)}
                          className="inline-flex items-center gap-1 rounded bg-accentBlue/15 hover:bg-accentBlue/25 text-accentBlue px-2 py-1 text-[11px]"
                        >
                          <BarChart3 className="h-3 w-3" />
                          Chart
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleRemoveFromWatchlist(item.id)}
                          className="inline-flex items-center rounded bg-accentRose/10 hover:bg-accentRose/20 text-accentRose p-1"
                          title="Remove"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Technical Stock Screener Section */}
      <div className="rounded-xl bg-panel border border-borderSubtle p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-white flex items-center gap-2">
              <Filter className="h-4 w-4 text-accentCyan" />
              Technical Stock Screener
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Scans verified historical OHLCV across Indian &amp; US equities
              using RSI(14), SMA(20/50), and MACD.
            </p>
          </div>

          {screener && (
            <span className="text-[11px] font-mono text-slate-400">
              Matched {screener.matched_count} of {screener.total_scanned} •{" "}
              {screener.source} ({screener.feed_type})
            </span>
          )}
        </div>

        {/* Filter Controls */}
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              Search Symbol / Name
            </label>
            <input
              type="text"
              value={searchFilter}
              onChange={(e) => setSearchFilter(e.target.value)}
              placeholder="RELIANCE, NVDA..."
              className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white"
            />
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              Market Region
            </label>
            <select
              value={region}
              onChange={(e) => setRegion(e.target.value)}
              className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white"
            >
              <option value="ALL">All Regions</option>
              <option value="INDIA">India (NSE / BSE)</option>
              <option value="INTERNATIONAL">International (US)</option>
              <option value="CRYPTO">Crypto</option>
              <option value="FOREX">Forex (Global &amp; INR)</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              Exchange &amp; Sector
            </label>
            <div className="flex gap-1.5">
              <select
                value={exchange}
                onChange={(e) =>
                  setExchange(e.target.value as ExchangeCode | "ALL")
                }
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-2 py-2 text-xs text-white"
              >
                <option value="ALL">All</option>
                <option value="NSE">NSE</option>
                <option value="BSE">BSE</option>
                <option value="NASDAQ">NASDAQ</option>
                <option value="NYSE">NYSE</option>
                <option value="INDEX">INDEX</option>
                <option value="CRYPTO">CRYPTO</option>
                <option value="FOREX">FOREX</option>
              </select>
              <select
                value={sector}
                onChange={(e) => setSector(e.target.value)}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-2 py-2 text-xs text-white"
              >
                <option value="ALL">All Sectors</option>
                <option value="IT Services">IT Services</option>
                <option value="Banking">Banking</option>
                <option value="Technology">Technology</option>
                <option value="Semiconductors">Semiconductors</option>
                <option value="Automobiles">Automobiles</option>
                <option value="Pharma">Pharma</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              Technical Signal
            </label>
            <select
              value={trend}
              onChange={(e) => setTrend(e.target.value)}
              className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white"
            >
              <option value="ALL">All Signals</option>
              <option value="ABOVE_SMA20">Price &gt; SMA 20</option>
              <option value="ABOVE_SMA50">Price &gt; SMA 50</option>
              <option value="GOLDEN_CROSS">SMA 20 &gt; SMA 50</option>
              <option value="BULLISH_MACD">Bullish MACD Histogram</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              RSI (14) Zone
            </label>
            <select
              value={rsiFilter}
              onChange={(e) => setRsiFilter(e.target.value)}
              className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white"
            >
              <option value="ALL">Any RSI</option>
              <option value="OVERSOLD">Oversold (&le; 35)</option>
              <option value="MOMENTUM">Momentum (50 - 70)</option>
              <option value="OVERBOUGHT">Overbought (&ge; 70)</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              Sort By
            </label>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white"
            >
              <option value="abs_change">Top Movers (%)</option>
              <option value="change_percent">Best Return %</option>
              <option value="volume">Highest Volume</option>
              <option value="rsi14">RSI (High to Low)</option>
              <option value="price">Highest Price</option>
            </select>
          </div>
        </div>

        {screenerError && (
          <div className="rounded-lg bg-accentRose/10 border border-accentRose/30 p-3 text-xs text-rose-200">
            {screenerError}
          </div>
        )}

        {loadingScreener ? (
          <div className="p-8 text-center text-xs text-slate-400">
            Scanning verified Indian &amp; International market feeds...
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-elevated/60 text-slate-400 uppercase text-[11px]">
                <tr>
                  <th className="px-4 py-2.5">Instrument</th>
                  <th className="px-4 py-2.5">Exchange</th>
                  <th className="px-4 py-2.5 text-right">Close</th>
                  <th className="px-4 py-2.5 text-right">1D %</th>
                  <th className="px-4 py-2.5 text-right">RSI (14)</th>
                  <th className="px-4 py-2.5 text-right">SMA 20</th>
                  <th className="px-4 py-2.5 text-center">Trend</th>
                  <th className="px-4 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle">
                {(screener?.items ?? []).map((row) => (
                  <tr
                    key={`${row.exchange}-${row.symbol}`}
                    className="hover:bg-elevated/30"
                  >
                    <td className="px-4 py-2.5">
                      <p className="font-semibold text-white">{row.symbol}</p>
                      <p className="text-[11px] text-slate-400">{row.name}</p>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-accentCyan">
                      {row.exchange}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-white">
                      {formatMoney(row.last_price, row.currency)}
                    </td>
                    <td
                      className={`px-4 py-2.5 text-right font-mono tabular-nums ${
                        row.change_percent >= 0
                          ? "text-accentEmerald"
                          : "text-accentRose"
                      }`}
                    >
                      {row.change_percent >= 0 ? "+" : ""}
                      {row.change_percent.toFixed(2)}%
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-slate-200">
                      {row.rsi14 !== null ? row.rsi14.toFixed(1) : "—"}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-slate-300">
                      {row.sma20 !== null
                        ? formatMoney(row.sma20, row.currency)
                        : "—"}
                    </td>
                    <td className="px-4 py-2.5 text-center">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                          row.trend_bias === "BULLISH"
                            ? "bg-accentEmerald/15 text-accentEmerald"
                            : row.trend_bias === "BEARISH"
                              ? "bg-accentRose/15 text-accentRose"
                              : "bg-slate-800 text-slate-300"
                        }`}
                      >
                        {row.trend_bias}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-right space-x-1.5">
                      <button
                        type="button"
                        onClick={() => navigate(`/stocks/${row.exchange}/${row.symbol}`)}
                        className="inline-flex items-center gap-1 rounded bg-canvas hover:bg-elevated border border-borderSubtle text-slate-200 px-2 py-1 text-[11px]"
                      >
                        Detail
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          void handleAddToWatchlist(row.symbol, row.exchange)
                        }
                        className="inline-flex items-center gap-1 rounded bg-elevated hover:bg-slate-800 border border-borderSubtle text-slate-200 px-2 py-1 text-[11px]"
                      >
                        <Star className="h-3 w-3 text-accentAmber" />
                        Watch
                      </button>
                      <button
                        type="button"
                        onClick={() => openChart(row.symbol, row.exchange)}
                        className="inline-flex items-center gap-1 rounded bg-accentBlue/15 hover:bg-accentBlue/25 text-accentBlue px-2 py-1 text-[11px]"
                      >
                        <BarChart3 className="h-3 w-3" />
                        Chart
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
