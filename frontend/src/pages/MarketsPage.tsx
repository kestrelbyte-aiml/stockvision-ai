import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import axios from "axios";
import {
  AlertTriangle,
  BrainCircuit,
  Briefcase,
  Globe,
  MessageSquare,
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
} from "../components/charts/CandlestickChart";
import { useQuoteStream } from "../hooks/useQuoteStream";
import {
  addWatchlistItem,
  fetchMarketHistory,
  fetchMarketQuote,
  fetchWatchlists,
  searchMarketInstruments,
} from "../services/api";
import type {
  ExchangeCode,
  HistoricalMarketData,
  InstrumentSearchResult,
  MarketQuote,
} from "../types/markets";
import { formatMoney } from "../utils/format";

const QUICK_TICKERS: { symbol: string; exchange: ExchangeCode; label: string }[] = [
  { symbol: "RELIANCE", exchange: "NSE", label: "RELIANCE (NSE)" },
  { symbol: "TCS", exchange: "NSE", label: "TCS (NSE)" },
  { symbol: "HDFCBANK", exchange: "NSE", label: "HDFCBANK (NSE)" },
  { symbol: "AAPL", exchange: "NASDAQ", label: "AAPL (US)" },
  { symbol: "NVDA", exchange: "NASDAQ", label: "NVDA (US)" },
  { symbol: "USDINR", exchange: "FOREX", label: "USD/INR (FX)" },
  { symbol: "EURUSD", exchange: "FOREX", label: "EUR/USD (FX)" },
  { symbol: "GBPUSD", exchange: "FOREX", label: "GBP/USD (FX)" },
];

const INTERVAL_OPTIONS = [
  { value: "1m", label: "1m (Live)", defaultPeriod: "1d" },
  { value: "5m", label: "5m", defaultPeriod: "5d" },
  { value: "15m", label: "15m", defaultPeriod: "5d" },
  { value: "1h", label: "1H", defaultPeriod: "1mo" },
  { value: "1d", label: "1D", defaultPeriod: "6mo" },
  { value: "1wk", label: "1W", defaultPeriod: "2y" },
];

const PERIOD_OPTIONS = ["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y"];

export function MarketsPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialSymbol = searchParams.get("symbol")?.toUpperCase() || "RELIANCE";
  const initialExchange = (searchParams.get("exchange")?.toUpperCase() ||
    "NSE") as ExchangeCode;

  const [selectedSymbol, setSelectedSymbol] = useState<string>(initialSymbol);
  const [selectedExchange, setSelectedExchange] =
    useState<ExchangeCode>(initialExchange);
  const [watchFeedback, setWatchFeedback] = useState<string | null>(null);
  const [interval, setInterval] = useState<string>("1d");
  const [period, setPeriod] = useState<string>("6mo");

  const [searchQuery, setSearchQuery] = useState<string>("");
  const [searchExchange, setSearchExchange] = useState<ExchangeCode | "ALL">("ALL");
  const [searchResults, setSearchResults] = useState<InstrumentSearchResult[]>([]);
  const [showDropdown, setShowDropdown] = useState<boolean>(false);

  const [quote, setQuote] = useState<MarketQuote | null>(null);
  const [history, setHistory] = useState<HistoricalMarketData | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const [activeIndicators, setActiveIndicators] = useState<ActiveIndicators>({
    sma20: true,
    sma50: true,
    ema12: false,
    bollinger: false,
    vwap: false,
    rsi14: true,
    macd: false,
  });

  const { liveQuote, streamStatus, feedNotice } = useQuoteStream(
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
      if (axios.isAxiosError(err)) {
        const detail = err.response?.data?.detail;
        setError(
          typeof detail === "string"
            ? detail
            : "Market data provider is currently unavailable."
        );
      } else {
        setError("Failed to fetch verified market data.");
      }
      setQuote(null);
      setHistory(null);
    } finally {
      setLoading(false);
    }
  }, [selectedSymbol, selectedExchange, interval, period]);

  useEffect(() => {
    const paramSym = searchParams.get("symbol")?.toUpperCase();
    const paramEx = searchParams.get("exchange")?.toUpperCase() as
      | ExchangeCode
      | undefined;
    if (paramSym) setSelectedSymbol(paramSym);
    if (paramEx && ["NSE", "BSE", "NASDAQ", "NYSE", "FOREX"].includes(paramEx)) {
      setSelectedExchange(paramEx);
    }
  }, [searchParams]);

  const handleQuickWatch = async () => {
    setWatchFeedback(null);
    try {
      const lists = await fetchWatchlists(false);
      if (lists.length > 0) {
        await addWatchlistItem(lists[0].id, selectedSymbol, selectedExchange);
        setWatchFeedback(`Added ${selectedSymbol} to ${lists[0].name}`);
      }
    } catch (err) {
      if (axios.isAxiosError(err) && typeof err.response?.data?.detail === "string") {
        setWatchFeedback(err.response.data.detail);
      } else {
        setWatchFeedback("Could not update watchlist.");
      }
    }
  };

  useEffect(() => {
    void loadMarketData();
  }, [loadMarketData]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      searchMarketInstruments(
        searchQuery,
        searchExchange === "ALL" ? undefined : searchExchange
      )
        .then(setSearchResults)
        .catch(() => setSearchResults([]));
    }, 200);
    return () => window.clearTimeout(timer);
  }, [searchQuery, searchExchange]);

  const toggleIndicator = (key: keyof ActiveIndicators) => {
    setActiveIndicators((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const isPositive = (displayQuote?.change ?? 0) >= 0;

  return (
    <div className="max-w-6xl mx-auto space-y-5">
      {/* Search & Exchange Filter */}
      <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[240px]">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onFocus={() => setShowDropdown(true)}
              onBlur={() => window.setTimeout(() => setShowDropdown(false), 180)}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setShowDropdown(true);
              }}
              placeholder="Search India (RELIANCE, TCS), US (AAPL, NVDA), or Forex (USDINR, EURUSD, GBPUSD)..."
              className="w-full rounded-lg bg-canvas border border-borderSubtle pl-9 pr-3 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-accentBlue"
            />
            {showDropdown && searchResults.length > 0 && (
              <div className="absolute z-20 mt-1 w-full max-h-64 overflow-y-auto rounded-xl bg-elevated border border-borderSubtle shadow-xl divide-y divide-borderSubtle">
                {searchResults.map((item) => (
                  <button
                    key={`${item.exchange}-${item.symbol}`}
                    type="button"
                    onMouseDown={() => {
                      setSelectedSymbol(item.symbol);
                      setSelectedExchange(item.exchange);
                      setSearchQuery("");
                      setShowDropdown(false);
                    }}
                    className="w-full px-3.5 py-2.5 text-left hover:bg-slate-800/80 flex items-center justify-between text-xs"
                  >
                    <div>
                      <span className="font-semibold text-white">
                        {item.symbol}
                      </span>{" "}
                      <span className="text-slate-400">— {item.name}</span>
                    </div>
                    <span className="font-mono text-[11px] rounded bg-panel px-2 py-0.5 text-accentCyan">
                      {item.exchange} • {item.currency}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>

          <select
            value={searchExchange}
            onChange={(e) =>
              setSearchExchange(e.target.value as ExchangeCode | "ALL")
            }
            className="rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs font-medium text-slate-200 focus:outline-none focus:border-accentBlue"
          >
            <option value="ALL">All Markets (India + Global + Forex)</option>
            <option value="NSE">NSE (India)</option>
            <option value="BSE">BSE (India)</option>
            <option value="NASDAQ">NASDAQ (US)</option>
            <option value="NYSE">NYSE (US)</option>
            <option value="FOREX">FOREX (Currencies)</option>
          </select>

          <button
            type="button"
            onClick={() =>
              navigate(
                `/forums?symbol=${encodeURIComponent(selectedSymbol)}&exchange=${selectedExchange}`
              )
            }
            className="inline-flex items-center gap-1.5 rounded-lg bg-panel hover:bg-elevated border border-borderSubtle px-3 py-2 text-xs font-medium text-slate-200 transition"
          >
            <MessageSquare className="h-3.5 w-3.5 text-accentBlue" />
            Forum
          </button>

          <button
            type="button"
            onClick={() =>
              navigate(
                `/ai?symbol=${encodeURIComponent(selectedSymbol)}&exchange=${selectedExchange}`
              )
            }
            className="inline-flex items-center gap-1.5 rounded-lg bg-accentCyan/15 hover:bg-accentCyan/25 border border-accentCyan/30 px-3 py-2 text-xs font-medium text-cyan-200 transition"
          >
            <BrainCircuit className="h-3.5 w-3.5 text-accentCyan" />
            Forecast AI
          </button>

          <button
            type="button"
            onClick={() =>
              navigate(
                `/trading?symbol=${encodeURIComponent(selectedSymbol)}&exchange=${selectedExchange}`
              )
            }
            className="inline-flex items-center gap-1.5 rounded-lg bg-accentEmerald/15 hover:bg-accentEmerald/25 border border-accentEmerald/30 px-3 py-2 text-xs font-medium text-emerald-200 transition"
          >
            <Briefcase className="h-3.5 w-3.5 text-accentEmerald" />
            Trade in Demo
          </button>

          <button
            type="button"
            onClick={() => void handleQuickWatch()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-accentAmber/15 hover:bg-accentAmber/25 border border-accentAmber/30 px-3 py-2 text-xs font-medium text-amber-200 transition"
          >
            <Star className="h-3.5 w-3.5 text-accentAmber" />
            Watch
          </button>

          <button
            type="button"
            onClick={() => void loadMarketData()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg bg-elevated hover:bg-slate-800 border border-borderSubtle px-3 py-2 text-xs font-medium text-slate-200 transition disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
        {watchFeedback && (
          <p className="text-[11px] font-mono text-amber-200">{watchFeedback}</p>
        )}

        {/* Quick Market Chips */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[11px] text-slate-400 inline-flex items-center gap-1">
            <Globe className="h-3.5 w-3.5" /> Quick Select:
          </span>
          {QUICK_TICKERS.map((qt) => {
            const active =
              qt.symbol === selectedSymbol && qt.exchange === selectedExchange;
            return (
              <button
                key={qt.label}
                type="button"
                onClick={() => {
                  setSelectedSymbol(qt.symbol);
                  setSelectedExchange(qt.exchange);
                }}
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

      {/* Quote Header & Provenance */}
      {displayQuote && (
        <div className="rounded-xl bg-panel border border-borderSubtle p-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-xl font-semibold text-white">
                {displayQuote.symbol}
              </h2>
              <span className="rounded bg-elevated px-2 py-0.5 text-[11px] font-mono text-accentCyan border border-borderSubtle">
                {displayQuote.exchange}
              </span>
              <span
                className={`rounded px-2 py-0.5 text-[11px] font-mono ${
                  displayQuote.market_status === "OPEN"
                    ? "bg-accentEmerald/15 text-accentEmerald"
                    : "bg-slate-800 text-slate-300"
                }`}
              >
                MARKET: {displayQuote.market_status}
              </span>
              <span
                className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-mono ${
                  !displayQuote.is_delayed
                    ? "bg-accentEmerald/15 border-accentEmerald/30 text-accentEmerald"
                    : "bg-accentAmber/10 border-accentAmber/30 text-amber-200"
                }`}
              >
                {displayQuote.source} • {displayQuote.feed_type}
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-1">
              {displayQuote.name} ({displayQuote.provider_symbol}) • As of{" "}
              {new Date(displayQuote.as_of_utc).toLocaleString()}
            </p>
          </div>

          <div className="text-right">
            <div className="flex items-center justify-end gap-3">
              <span className="text-2xl font-semibold text-white tabular-nums">
                {formatMoney(displayQuote.last_price, displayQuote.currency)}
              </span>
              <span
                className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-mono tabular-nums ${
                  isPositive
                    ? "bg-accentEmerald/15 text-accentEmerald"
                    : "bg-accentRose/15 text-accentRose"
                }`}
              >
                {isPositive ? (
                  <TrendingUp className="h-3.5 w-3.5" />
                ) : (
                  <TrendingDown className="h-3.5 w-3.5" />
                )}
                {isPositive ? "+" : ""}
                {displayQuote.change.toFixed(2)} ({isPositive ? "+" : ""}
                {displayQuote.change_percent.toFixed(2)}%)
              </span>
            </div>

            <div className="mt-1.5 flex items-center justify-end gap-3 text-[11px] font-mono text-slate-400">
              <span>
                H:{" "}
                {displayQuote.day_high
                  ? formatMoney(displayQuote.day_high, displayQuote.currency)
                  : "—"}
              </span>
              <span>
                L:{" "}
                {displayQuote.day_low
                  ? formatMoney(displayQuote.day_low, displayQuote.currency)
                  : "—"}
              </span>
              <span className="inline-flex items-center gap-1">
                <Radio
                  className={`h-3 w-3 ${
                    streamStatus === "CONNECTED"
                      ? "text-accentEmerald"
                      : "text-accentAmber"
                  }`}
                />
                WS: {streamStatus}
              </span>
            </div>
          </div>
        </div>
      )}

      {(error || feedNotice) && (
        <div className="rounded-xl bg-accentRose/10 border border-accentRose/30 p-4 flex items-start gap-3 text-xs text-rose-200">
          <AlertTriangle className="h-4 w-4 text-accentRose shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">
              Verified Market Data Unavailable (No Fake Fallback Used)
            </p>
            <p className="text-rose-300/90 mt-1">{error || feedNotice}</p>
          </div>
        </div>
      )}

      {/* Chart Controls */}
      <div className="rounded-xl bg-panel border border-borderSubtle p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[11px] font-medium text-slate-400">
            Interval:
          </span>
          {INTERVAL_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => {
                setInterval(opt.value);
                if (opt.value === "1m") {
                  setPeriod("1d");
                } else if (
                  (opt.value === "5m" || opt.value === "15m") &&
                  !["1d", "5d", "1mo"].includes(period)
                ) {
                  setPeriod(opt.defaultPeriod);
                }
              }}
              className={`rounded-md px-2.5 py-1 text-xs font-mono transition ${
                interval === opt.value
                  ? "bg-accentBlue text-white"
                  : "bg-canvas text-slate-300 border border-borderSubtle hover:bg-elevated"
              }`}
            >
              {opt.label}
            </button>
          ))}

          <span className="text-[11px] font-medium text-slate-400 ml-2">
            Range:
          </span>
          {PERIOD_OPTIONS.map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => setPeriod(p)}
              className={`rounded-md px-2 py-1 text-xs font-mono transition ${
                period === p
                  ? "bg-accentCyan/20 text-accentCyan border border-accentCyan/40"
                  : "bg-canvas text-slate-300 border border-borderSubtle hover:bg-elevated"
              }`}
            >
              {p.toUpperCase()}
            </button>
          ))}
        </div>

        {/* Indicator Toggles */}
        <div className="flex flex-wrap items-center gap-1.5">
          {(
            [
              ["sma20", "SMA 20"],
              ["sma50", "SMA 50"],
              ["ema12", "EMA 12"],
              ["bollinger", "Bollinger"],
              ["vwap", "VWAP"],
              ["rsi14", "RSI 14"],
              ["macd", "MACD"],
            ] as [keyof ActiveIndicators, string][]
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => toggleIndicator(key)}
              className={`rounded-md px-2.5 py-1 text-[11px] font-mono transition border ${
                activeIndicators[key]
                  ? "bg-accentBlue/20 text-accentBlue border-accentBlue/40"
                  : "bg-canvas text-slate-400 border-borderSubtle hover:text-slate-200"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* Candlestick Chart */}
      {loading && !history ? (
        <div className="rounded-xl bg-panel border border-borderSubtle h-[410px] flex items-center justify-center text-sm text-slate-400">
          Loading verified OHLCV candlesticks for {selectedSymbol} (
          {selectedExchange})...
        </div>
      ) : history && history.candles.length > 0 ? (
        <CandlestickChart
          candles={history.candles}
          indicators={history.indicators}
          activeIndicators={activeIndicators}
          liveQuote={displayQuote}
        />
      ) : null}
    </div>
  );
}
