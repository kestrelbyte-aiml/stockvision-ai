import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import axios from "axios";
import {
  AlertTriangle,
  BookmarkCheck,
  BrainCircuit,
  Briefcase,
  Camera,
  ExternalLink,
  Globe,
  MessageSquare,
  PenTool,
  Radio,
  RefreshCw,
  Search,
  Star,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import {
  CandlestickChart,
  type ActiveIndicators,
  type ChartSeriesStyle,
  type ChartStudioHandle,
  type TrendlineAnchor,
} from "../components/charts/CandlestickChart";
import { useToast } from "../context/ToastContext";
import { useQuoteStream } from "../hooks/useQuoteStream";
import {
  addWatchlistItem,
  fetchChartLayouts,
  fetchMarketHistory,
  fetchMarketQuote,
  fetchWatchlists,
  saveChartLayout,
  searchMarketInstruments,
} from "../services/api";
import type {
  ExchangeCode,
  HistoricalMarketData,
  InstrumentSearchResult,
  MarketQuote,
} from "../types/markets";
import type { SavedChartLayoutItem } from "../types/quant";
import { formatMoney } from "../utils/format";

const QUICK_TICKERS: { symbol: string; exchange: ExchangeCode; label: string }[] = [
  { symbol: "BTCUSD", exchange: "CRYPTO", label: "BTC/USD (Live 24/7)" },
  { symbol: "ETHUSD", exchange: "CRYPTO", label: "ETH/USD (Live 24/7)" },
  { symbol: "EURUSD", exchange: "FOREX", label: "EUR/USD (Live FX)" },
  { symbol: "USDINR", exchange: "FOREX", label: "USD/INR (FX)" },
  { symbol: "NIFTY50", exchange: "INDEX", label: "NIFTY 50" },
  { symbol: "SENSEX", exchange: "INDEX", label: "SENSEX" },
  { symbol: "RELIANCE", exchange: "NSE", label: "RELIANCE (NSE)" },
  { symbol: "TCS", exchange: "NSE", label: "TCS (NSE)" },
  { symbol: "AAPL", exchange: "NASDAQ", label: "AAPL (US)" },
  { symbol: "NVDA", exchange: "NASDAQ", label: "NVDA (US)" },
];

const INTERVAL_OPTIONS = [
  { value: "1m", label: "1m", defaultPeriod: "1d" },
  { value: "5m", label: "5m", defaultPeriod: "5d" },
  { value: "15m", label: "15m", defaultPeriod: "5d" },
  { value: "1h", label: "1H", defaultPeriod: "1mo" },
  { value: "1d", label: "1D", defaultPeriod: "6mo" },
  { value: "1wk", label: "1W", defaultPeriod: "2y" },
  { value: "1mo", label: "1M", defaultPeriod: "5y" },
];

const PERIOD_OPTIONS = ["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y"];

function CandleCountdown({
  interval,
  isOpen,
}: {
  interval: string;
  isOpen: boolean;
}) {
  const [label, setLabel] = useState("");

  useEffect(() => {
    const secMap: Record<string, number> = {
      "1m": 60,
      "5m": 300,
      "15m": 900,
      "1h": 3600,
    };
    const barSec = secMap[interval];
    if (!barSec || !isOpen) {
      setLabel("");
      return;
    }
    const tick = () => {
      const nowSec = Math.floor(Date.now() / 1000);
      const rem = barSec - (nowSec % barSec);
      const mins = Math.floor(rem / 60);
      const secs = rem % 60;
      setLabel(`${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`);
    };
    tick();
    const t = window.setInterval(tick, 1000);
    return () => window.clearInterval(t);
  }, [interval, isOpen]);

  if (!label) return null;
  return (
    <span className="rounded bg-canvas border border-borderSubtle px-2.5 py-1 font-mono text-[11px] text-accentEmerald">
      Next {interval} Candle: {label}
    </span>
  );
}

export function MarketsPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { notify } = useToast();
  const chartStudioRef = useRef<ChartStudioHandle | null>(null);

  const hasQueryParam = Boolean(searchParams.get("symbol"));
  const initialSymbol = searchParams.get("symbol")?.toUpperCase() || "BTCUSD";
  const initialExchange = (searchParams.get("exchange")?.toUpperCase() ||
    "CRYPTO") as ExchangeCode;

  const [selectedSymbol, setSelectedSymbol] = useState<string>(initialSymbol);
  const [selectedExchange, setSelectedExchange] =
    useState<ExchangeCode>(initialExchange);
  const [watchFeedback, setWatchFeedback] = useState<string | null>(null);
  const [interval, setInterval] = useState<string>(hasQueryParam ? "1d" : "1m");
  const [period, setPeriod] = useState<string>(hasQueryParam ? "6mo" : "1d");
  const [chartType, setChartType] = useState<ChartSeriesStyle>("CANDLESTICK");

  // Sync URL query params when navigating via LiveTickerTape or Dashboard links
  const urlSym = searchParams.get("symbol")?.toUpperCase();
  const urlEx = searchParams.get("exchange")?.toUpperCase() as ExchangeCode | undefined;
  useEffect(() => {
    if (urlSym && urlEx) {
      setSelectedSymbol(urlSym);
      setSelectedExchange(urlEx);
      if (urlEx === "CRYPTO" || urlEx === "FOREX") {
        setInterval("1m");
        setPeriod("1d");
      } else {
        setInterval("1d");
        setPeriod("6mo");
      }
      setTrendline(null);
    }
  }, [urlSym, urlEx]);

  const [searchQuery, setSearchQuery] = useState<string>("");
  const [searchExchange, setSearchExchange] = useState<ExchangeCode | "ALL">("ALL");
  const [searchResults, setSearchResults] = useState<InstrumentSearchResult[]>([]);
  const [showDropdown, setShowDropdown] = useState<boolean>(false);

  const [quote, setQuote] = useState<MarketQuote | null>(null);
  const [history, setHistory] = useState<HistoricalMarketData | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const [layouts, setLayouts] = useState<SavedChartLayoutItem[]>([]);
  const [layoutName, setLayoutName] = useState<string>("");

  const [drawingMode, setDrawingMode] = useState<boolean>(false);
  const [pendingPoint, setPendingPoint] = useState<TrendlineAnchor | null>(null);
  const [trendline, setTrendline] = useState<[TrendlineAnchor, TrendlineAnchor] | null>(null);

  const [activeIndicators, setActiveIndicators] = useState<ActiveIndicators>({
    sma20: true,
    sma50: true,
    ema12: false,
    ema26: false,
    bollinger: false,
    vwap: false,
    rsi14: true,
    macd: false,
    fibonacci: false,
    supportResistance: false,
    maCrossovers: false,
  });

  const { liveQuote, streamStatus, feedNotice, lastTickAt, tickCount } = useQuoteStream(
    selectedSymbol,
    selectedExchange
  );

  const displayQuote = useMemo(() => {
    if (
      liveQuote &&
      liveQuote.symbol === selectedSymbol &&
      liveQuote.exchange === selectedExchange
    ) {
      return liveQuote;
    }
    return quote;
  }, [liveQuote, quote, selectedSymbol, selectedExchange]);

  useEffect(() => {
    fetchChartLayouts().then(setLayouts).catch(() => setLayouts([]));
  }, []);

  const loadMarketData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [quoteRes, histRes] = await Promise.all([
        fetchMarketQuote(selectedSymbol, selectedExchange),
        fetchMarketHistory({
          symbol: selectedSymbol,
          exchange: selectedExchange,
          interval,
          period,
        }),
      ]);
      setQuote(quoteRes);
      setHistory(histRes);
    } catch (err) {
      if (axios.isAxiosError(err) && typeof err.response?.data?.detail === "string") {
        setError(err.response.data.detail);
      } else {
        setError("Failed to fetch verified market data from backend.");
      }
      setQuote(null);
      setHistory(null);
    } finally {
      setLoading(false);
    }
  }, [selectedSymbol, selectedExchange, interval, period]);

  useEffect(() => {
    void loadMarketData();
  }, [loadMarketData]);

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(() => {
      searchMarketInstruments(
        searchQuery,
        searchExchange === "ALL" ? undefined : searchExchange
      )
        .then((items) => {
          if (active) setSearchResults(items);
        })
        .catch(() => {
          if (active) setSearchResults([]);
        });
    }, 200);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [searchQuery, searchExchange]);

  const handleSelectInstrument = (symbol: string, exchange: ExchangeCode) => {
    setSelectedSymbol(symbol);
    setSelectedExchange(exchange);
    if (exchange === "CRYPTO" || exchange === "FOREX") {
      setInterval("1m");
      setPeriod("1d");
    }
    setTrendline(null);
    setShowDropdown(false);
  };

  const handleIntervalChange = (newInterval: string) => {
    const opt = INTERVAL_OPTIONS.find((item) => item.value === newInterval);
    setInterval(newInterval);
    if (opt) setPeriod(opt.defaultPeriod);
  };

  const toggleIndicator = (key: keyof ActiveIndicators) => {
    setActiveIndicators((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const handleTrendPointClick = useCallback(
    (pt: TrendlineAnchor) => {
      if (!pendingPoint) {
        setPendingPoint(pt);
        notify("First trendline point set. Click second bar to complete line.", "info");
      } else {
        setTrendline([pendingPoint, pt]);
        setPendingPoint(null);
        setDrawingMode(false);
        notify("Trendline drawn on Chart Studio.", "success");
      }
    },
    [pendingPoint, notify]
  );

  const handleSaveLayout = async () => {
    const name = layoutName.trim() || `${selectedSymbol} ${interval} Studio`;
    try {
      const saved = await saveChartLayout({
        name,
        symbol: selectedSymbol,
        exchange: selectedExchange,
        interval,
        period,
        chart_type: chartType,
        config: { activeIndicators },
      });
      setLayouts((prev) => [saved, ...prev]);
      setLayoutName("");
      notify(`Chart layout "${saved.name}" saved.`, "success");
    } catch {
      notify("Failed to save chart layout.", "error");
    }
  };

  const applySavedLayout = (lay: SavedChartLayoutItem) => {
    setSelectedSymbol(lay.symbol);
    setSelectedExchange(lay.exchange as ExchangeCode);
    setInterval(lay.interval);
    setPeriod(lay.period);
    setChartType((lay.chart_type as ChartSeriesStyle) || "CANDLESTICK");
    const savedInd = lay.config?.activeIndicators as Partial<ActiveIndicators> | undefined;
    if (savedInd) {
      setActiveIndicators((prev) => ({ ...prev, ...savedInd }));
    }
    notify(`Loaded layout "${lay.name}".`, "info");
  };

  const handleAddWatchlist = async () => {
    setWatchFeedback(null);
    try {
      const lists = await fetchWatchlists();
      if (lists.length === 0) {
        setWatchFeedback("Create a watchlist in Screener & Watchlists first.");
        return;
      }
      await addWatchlistItem(lists[0].id, selectedSymbol, selectedExchange);
      setWatchFeedback(`Added to "${lists[0].name}".`);
      notify(`${selectedSymbol} added to ${lists[0].name}.`, "success");
    } catch (err) {
      if (axios.isAxiosError(err) && typeof err.response?.data?.detail === "string") {
        setWatchFeedback(err.response.data.detail);
      } else {
        setWatchFeedback("Could not add to watchlist.");
      }
    }
  };

  const isPositive = (displayQuote?.change ?? 0) >= 0;

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      {/* Search Bar & Quick Multi-Market Tickers */}
      <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
        <div className="flex flex-col md:flex-row gap-3 items-stretch md:items-center">
          <div className="flex items-center gap-2">
            <Globe className="h-4 w-4 text-accentCyan shrink-0" />
            <select
              value={searchExchange}
              onChange={(e) =>
                setSearchExchange(e.target.value as ExchangeCode | "ALL")
              }
              className="rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-accentBlue"
            >
              <option value="ALL">All Markets</option>
              <option value="INDEX">Global Indices</option>
              <option value="NSE">NSE (India)</option>
              <option value="BSE">BSE (India)</option>
              <option value="NASDAQ">NASDAQ (US)</option>
              <option value="NYSE">NYSE (US)</option>
              <option value="CRYPTO">Crypto</option>
              <option value="FOREX">FOREX</option>
            </select>
          </div>

          <div className="relative flex-1">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={searchQuery}
              onFocus={() => setShowDropdown(true)}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setShowDropdown(true);
              }}
              placeholder="Search Indian, US, Index, Crypto, or Forex..."
              className="w-full rounded-lg bg-canvas border border-borderSubtle pl-9 pr-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-accentBlue"
            />
            {showDropdown && searchResults.length > 0 && (
              <div className="absolute left-0 right-0 mt-1.5 z-40 rounded-xl bg-elevated border border-borderSubtle shadow-xl max-h-64 overflow-y-auto">
                {searchResults.map((item) => (
                  <button
                    key={`${item.exchange}-${item.symbol}`}
                    type="button"
                    onClick={() =>
                      handleSelectInstrument(item.symbol, item.exchange)
                    }
                    className="w-full px-3.5 py-2.5 text-left hover:bg-panel flex items-center justify-between text-xs border-b border-borderSubtle/50 last:border-b-0"
                  >
                    <div>
                      <span className="font-semibold text-white font-mono">
                        {item.symbol}
                      </span>{" "}
                      <span className="text-slate-400">— {item.name}</span>
                    </div>
                    <span className="rounded bg-canvas px-2 py-0.5 text-[10px] font-mono text-accentCyan border border-borderSubtle">
                      {item.exchange} • {item.currency}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={() => void loadMarketData()}
            disabled={loading}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-elevated hover:bg-borderSubtle border border-borderSubtle px-3.5 py-2 text-xs font-medium text-slate-200 transition"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {QUICK_TICKERS.map((qt) => {
            const active =
              selectedSymbol === qt.symbol && selectedExchange === qt.exchange;
            return (
              <button
                key={`${qt.exchange}-${qt.symbol}`}
                type="button"
                onClick={() => handleSelectInstrument(qt.symbol, qt.exchange)}
                className={`rounded-md px-2.5 py-1 text-[11px] font-mono transition ${
                  active
                    ? "bg-accentBlue text-white"
                    : "bg-canvas hover:bg-elevated text-slate-300 border border-borderSubtle"
                }`}
              >
                {qt.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Live Quote Summary Header */}
      {displayQuote && (
        <div className="rounded-xl bg-panel border border-borderSubtle p-5 space-y-4">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-xl font-bold text-white">{displayQuote.name}</h2>
              <span className="rounded bg-elevated px-2 py-0.5 text-[11px] font-mono text-accentCyan border border-borderSubtle">
                {displayQuote.provider_symbol} • {displayQuote.exchange}
              </span>
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                  displayQuote.market_status === "OPEN"
                    ? "bg-accentEmerald/20 text-accentEmerald"
                    : "bg-slate-700/60 text-slate-300"
                }`}
              >
                {displayQuote.market_status}
              </span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                  streamStatus === "CONNECTED"
                    ? "bg-accentEmerald/20 text-accentEmerald"
                    : "bg-slate-700/60 text-slate-300"
                }`}
              >
                <Radio className="h-3 w-3" />
                {streamStatus}
              </span>
            </div>

            <div className="flex flex-wrap items-baseline gap-3 pt-1">
              <span className="text-3xl font-bold font-mono tabular-nums text-white">
                {formatMoney(displayQuote.last_price, displayQuote.currency)}
              </span>
              <span
                className={`inline-flex items-center gap-1 text-sm font-mono font-semibold tabular-nums ${
                  isPositive ? "text-accentEmerald" : "text-accentRose"
                }`}
              >
                {isPositive ? (
                  <TrendingUp className="h-4 w-4" />
                ) : (
                  <TrendingDown className="h-4 w-4" />
                )}
                {isPositive ? "+" : ""}
                {displayQuote.change.toFixed(2)} ({isPositive ? "+" : ""}
                {displayQuote.change_percent.toFixed(2)}%)
              </span>
            </div>
            <p className="text-[11px] text-slate-400">
              Source: {displayQuote.source} ({displayQuote.feed_type}) • As of{" "}
              {new Date(displayQuote.as_of_utc).toLocaleString()}
              {feedNotice ? ` • ${feedNotice}` : ""}
            </p>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() =>
                  navigate(`/stocks/${selectedExchange}/${selectedSymbol}`)
                }
                className="inline-flex items-center gap-1 rounded-lg bg-elevated hover:bg-borderSubtle border border-borderSubtle px-3 py-2 text-xs text-slate-200"
              >
                <ExternalLink className="h-3.5 w-3.5 text-accentCyan" /> Full Detail &amp; DNA
              </button>
              <button
                type="button"
                onClick={() =>
                  navigate(`/trading?symbol=${selectedSymbol}&exchange=${selectedExchange}`)
                }
                className="inline-flex items-center gap-1 rounded-lg bg-accentBlue hover:bg-blue-600 px-3 py-2 text-xs font-semibold text-white"
              >
                <Briefcase className="h-3.5 w-3.5" /> Trade
              </button>
              <button
                type="button"
                onClick={() =>
                  navigate(`/ai?symbol=${selectedSymbol}&exchange=${selectedExchange}`)
                }
                className="inline-flex items-center gap-1 rounded-lg bg-elevated hover:bg-borderSubtle border border-borderSubtle px-3 py-2 text-xs text-slate-200"
              >
                <BrainCircuit className="h-3.5 w-3.5 text-accentCyan" /> Forecast
              </button>
              <button
                type="button"
                onClick={() => void handleAddWatchlist()}
                className="inline-flex items-center gap-1 rounded-lg bg-elevated hover:bg-borderSubtle border border-borderSubtle px-3 py-2 text-xs text-slate-200"
              >
                <Star className="h-3.5 w-3.5 text-accentAmber" /> Watchlist
              </button>
              <button
                type="button"
                onClick={() =>
                  navigate(`/forums?symbol=${selectedSymbol}&exchange=${selectedExchange}`)
                }
                className="inline-flex items-center gap-1 rounded-lg bg-elevated hover:bg-borderSubtle border border-borderSubtle px-3 py-2 text-xs text-slate-200"
              >
                <MessageSquare className="h-3.5 w-3.5 text-accentBlue" /> Forum
              </button>
            </div>
          </div>
          {watchFeedback && (
            <p className="text-[11px] text-accentCyan">{watchFeedback}</p>
          )}

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
            <div className="rounded-lg bg-canvas border border-borderSubtle px-3 py-2">
              <div className="text-[10px] text-slate-400">Day High</div>
              <div className="text-slate-100 tabular-nums whitespace-nowrap">
                {displayQuote.day_high !== null
                  ? formatMoney(displayQuote.day_high, displayQuote.currency)
                  : "—"}
              </div>
            </div>
            <div className="rounded-lg bg-canvas border border-borderSubtle px-3 py-2">
              <div className="text-[10px] text-slate-400">Day Low</div>
              <div className="text-slate-100 tabular-nums whitespace-nowrap">
                {displayQuote.day_low !== null
                  ? formatMoney(displayQuote.day_low, displayQuote.currency)
                  : "—"}
              </div>
            </div>
            <div className="rounded-lg bg-canvas border border-borderSubtle px-3 py-2">
              <div className="text-[10px] text-slate-400">52W H / L</div>
              <div className="text-slate-100 tabular-nums whitespace-nowrap">
                {displayQuote.fifty_two_week_high ?? "—"} /{" "}
                {displayQuote.fifty_two_week_low ?? "—"}
              </div>
            </div>
            <div className="rounded-lg bg-canvas border border-borderSubtle px-3 py-2">
              <div className="text-[10px] text-slate-400">Volume</div>
              <div className="text-slate-100 tabular-nums whitespace-nowrap">
                {displayQuote.volume !== null
                  ? displayQuote.volume.toLocaleString()
                  : "—"}
              </div>
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="rounded-xl bg-accentRose/15 border border-accentRose/40 p-4 flex items-center gap-3 text-xs text-rose-200">
          <AlertTriangle className="h-5 w-5 text-accentRose shrink-0" />
          <div>
            <p className="font-semibold">Verified Market Data Unavailable</p>
            <p className="mt-0.5 text-rose-200/80">{error}</p>
          </div>
        </div>
      )}

      {/* Chart Studio Toolbar */}
      <div className="rounded-xl bg-panel border border-borderSubtle p-3.5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {/* Series Style */}
            <div className="flex items-center gap-1 rounded-lg bg-canvas border border-borderSubtle p-0.5">
              {(
                [
                  { id: "CANDLESTICK", label: "Candle" },
                  { id: "HEIKIN_ASHI", label: "Heikin-Ashi" },
                  { id: "OHLC", label: "OHLC" },
                  { id: "LINE", label: "Line" },
                  { id: "AREA", label: "Area" },
                ] as const
              ).map((st) => (
                <button
                  key={st.id}
                  type="button"
                  onClick={() => setChartType(st.id)}
                  className={`rounded-md px-2 py-1 text-[11px] font-medium ${
                    chartType === st.id
                      ? "bg-accentCyan text-slate-950 font-semibold"
                      : "text-slate-300 hover:text-white"
                  }`}
                >
                  {st.label}
                </button>
              ))}
            </div>

            {/* Intervals */}
            <div className="flex items-center gap-1 rounded-lg bg-canvas border border-borderSubtle p-0.5">
              {INTERVAL_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => handleIntervalChange(opt.value)}
                  className={`rounded-md px-2 py-1 text-[11px] font-mono ${
                    interval === opt.value
                      ? "bg-accentBlue text-white font-semibold"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            <select
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              className="rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1 text-xs font-mono text-slate-200"
            >
              {PERIOD_OPTIONS.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setPendingPoint(null);
                setDrawingMode((v) => !v);
              }}
              className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-medium border ${
                drawingMode
                  ? "bg-accentAmber/20 border-accentAmber text-amber-200"
                  : "bg-canvas border-borderSubtle text-slate-300"
              }`}
            >
              <PenTool className="h-3 w-3" />
              {drawingMode ? "Click 2 Bars..." : "Draw Trendline"}
            </button>
            {trendline && (
              <button
                type="button"
                onClick={() => setTrendline(null)}
                className="rounded-lg bg-canvas border border-borderSubtle px-2 py-1 text-[11px] text-rose-300"
              >
                Clear Line
              </button>
            )}
            <button
              type="button"
              onClick={() =>
                chartStudioRef.current?.exportPng(
                  `${selectedSymbol}_${interval}.png`
                )
              }
              className="inline-flex items-center gap-1 rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1 text-[11px] text-slate-200 hover:bg-elevated"
            >
              <Camera className="h-3 w-3 text-accentCyan" /> Export PNG
            </button>
          </div>
        </div>

        {/* Indicators + Analytical Overlays */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-1 border-t border-borderSubtle/60">
          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            {(
              [
                { key: "sma20", label: "SMA 20" },
                { key: "sma50", label: "SMA 50" },
                { key: "ema12", label: "EMA 12" },
                { key: "ema26", label: "EMA 26" },
                { key: "bollinger", label: "Bollinger" },
                { key: "vwap", label: "VWAP" },
                { key: "rsi14", label: "RSI (14)" },
                { key: "macd", label: "MACD" },
                { key: "fibonacci", label: "Fibonacci" },
                { key: "supportResistance", label: "S & R Pivots" },
                { key: "maCrossovers", label: "MA Crossovers" },
              ] as const
            ).map((ind) => (
              <button
                key={ind.key}
                type="button"
                onClick={() => toggleIndicator(ind.key)}
                className={`rounded-md px-2 py-1 font-medium border transition ${
                  activeIndicators[ind.key]
                    ? "bg-accentBlue/15 border-accentBlue/40 text-accentBlue"
                    : "bg-canvas border-borderSubtle text-slate-400 hover:text-slate-200"
                }`}
              >
                {ind.label}
              </button>
            ))}
          </div>

          {/* Save / Load Chart Studio Layout */}
          <div className="flex flex-wrap items-center gap-1.5">
            <input
              type="text"
              value={layoutName}
              onChange={(e) => setLayoutName(e.target.value)}
              placeholder="Layout name..."
              className="w-32 rounded-lg bg-canvas border border-borderSubtle px-2 py-1 text-[11px] text-white"
            />
            <button
              type="button"
              onClick={() => void handleSaveLayout()}
              className="inline-flex items-center gap-1 rounded-lg bg-elevated border border-borderSubtle px-2.5 py-1 text-[11px] text-white"
            >
              <BookmarkCheck className="h-3 w-3 text-accentEmerald" /> Save Layout
            </button>
            {layouts.length > 0 && (
              <select
                defaultValue=""
                onChange={(e) => {
                  const found = layouts.find((l) => l.id === e.target.value);
                  if (found) applySavedLayout(found);
                }}
                className="rounded-lg bg-canvas border border-borderSubtle px-2 py-1 text-[11px] text-slate-300"
              >
                <option value="">Load Saved ({layouts.length})...</option>
                {layouts.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.name} ({l.symbol})
                  </option>
                ))}
              </select>
            )}
          </div>
        </div>
      </div>

      {/* TradingView-style Live Feed Status & Next-Candle Countdown */}
      {displayQuote && (
        <div className="rounded-xl bg-panel border border-borderSubtle px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex flex-wrap items-center gap-3">
            <span className="inline-flex items-center gap-1.5 font-mono">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  displayQuote.market_status === "OPEN"
                    ? "bg-accentEmerald animate-pulse"
                    : "bg-slate-500"
                }`}
              />
              <span className="font-semibold text-white">
                {displayQuote.market_status === "OPEN"
                  ? "LIVE CANDLE STREAMING"
                  : `EXCHANGE ${displayQuote.market_status}`}
              </span>
            </span>
            <span className="font-mono text-slate-400">
              {displayQuote.source} ({displayQuote.feed_type})
            </span>
            {tickCount > 0 && lastTickAt && (
              <span className="font-mono text-[11px] text-accentCyan">
                Tick #{tickCount} @ {new Date(lastTickAt).toLocaleTimeString()}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <CandleCountdown
              interval={interval}
              isOpen={displayQuote.market_status === "OPEN"}
            />
            {displayQuote.market_status !== "OPEN" && (
              <button
                type="button"
                onClick={() => handleSelectInstrument("BTCUSD", "CRYPTO")}
                className="rounded-lg bg-accentEmerald/15 hover:bg-accentEmerald/25 border border-accentEmerald/40 px-2.5 py-1 text-[11px] font-medium text-accentEmerald"
              >
                Market closed — Switch to BTC/USD (24/7 Live Ticks)
              </button>
            )}
          </div>
        </div>
      )}

      {/* Main Chart Studio View */}
      {loading && !history ? (
        <div className="rounded-xl bg-panel border border-borderSubtle h-[430px] flex items-center justify-center text-xs text-slate-400">
          Fetching verified OHLCV data and computing technical indicators...
        </div>
      ) : history ? (
        <CandlestickChart
          ref={chartStudioRef}
          candles={history.candles}
          indicators={history.indicators}
          activeIndicators={activeIndicators}
          chartType={chartType}
          interval={interval}
          liveQuote={displayQuote}
          trendlinePoints={trendline}
          drawingMode={drawingMode}
          onSelectTrendPoint={handleTrendPointClick}
        />
      ) : null}
    </div>
  );
}
