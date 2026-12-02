import { useCallback, useEffect, useState, type FormEvent } from "react";
import axios from "axios";
import {
  AlertTriangle,
  ExternalLink,
  Newspaper,
  RefreshCw,
  Search,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import { fetchNewsSentiment } from "../services/api";
import type { ExchangeCode } from "../types/markets";
import type { SentimentLabel, SentimentSummary } from "../types/phase4";

const QUICK_TOPICS: {
  label: string;
  symbol?: string;
  exchange?: ExchangeCode;
  query?: string;
}[] = [
  { label: "Market Overview" },
  { label: "RELIANCE (NSE)", symbol: "RELIANCE", exchange: "NSE" },
  { label: "TCS (NSE)", symbol: "TCS", exchange: "NSE" },
  { label: "HDFCBANK (NSE)", symbol: "HDFCBANK", exchange: "NSE" },
  { label: "AAPL (NASDAQ)", symbol: "AAPL", exchange: "NASDAQ" },
  { label: "NVDA (NASDAQ)", symbol: "NVDA", exchange: "NASDAQ" },
  { label: "USD/INR (Forex)", symbol: "USDINR", exchange: "FOREX" },
  { label: "EUR/USD (Forex)", symbol: "EURUSD", exchange: "FOREX" },
];

function badgeStyle(label: SentimentLabel): string {
  if (label === "BULLISH") {
    return "bg-accentEmerald/15 text-accentEmerald border-accentEmerald/30";
  }
  if (label === "BEARISH") {
    return "bg-accentRose/15 text-accentRose border-accentRose/30";
  }
  return "bg-slate-800 text-slate-300 border-borderSubtle";
}

export function NewsSentimentPage() {
  const [selectedLabel, setSelectedLabel] = useState<string>("Market Overview");
  const [customQuery, setCustomQuery] = useState<string>("");
  const [data, setData] = useState<SentimentSummary | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadNews = useCallback(
    async (opts: {
      symbol?: string;
      exchange?: ExchangeCode;
      query?: string;
    }) => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchNewsSentiment({ ...opts, limit: 15 });
        setData(res);
      } catch (err) {
        if (axios.isAxiosError(err) && typeof err.response?.data?.detail === "string") {
          setError(err.response.data.detail);
        } else {
          setError("Unable to retrieve financial news feeds right now.");
        }
        setData(null);
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    void loadNews({});
  }, [loadNews]);

  const handleSearch = (e: FormEvent) => {
    e.preventDefault();
    if (!customQuery.trim()) return;
    setSelectedLabel(customQuery.trim());
    void loadNews({ query: customQuery.trim() });
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-white flex items-center gap-2">
            <Newspaper className="h-5 w-5 text-accentCyan" />
            Market News &amp; NLP Sentiment
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Live financial headlines scored with finance-tuned VADER NLP
            polarity analysis.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadNews(customQuery ? { query: customQuery } : {})}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg bg-elevated hover:bg-slate-800 border border-borderSubtle px-3 py-2 text-xs text-slate-200 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh News
        </button>
      </div>

      {/* Topic Selector & Search */}
      <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
        <form onSubmit={handleSearch} className="flex gap-2">
          <div className="relative flex-1">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={customQuery}
              onChange={(e) => setCustomQuery(e.target.value)}
              placeholder="Search company, sector, or index (e.g. Nifty 50, Tata Motors, Federal Reserve)..."
              className="w-full rounded-lg bg-canvas border border-borderSubtle pl-9 pr-3 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-accentBlue"
            />
          </div>
          <button
            type="submit"
            className="rounded-lg bg-accentBlue hover:bg-blue-600 px-4 py-2 text-xs font-medium text-white"
          >
            Analyze
          </button>
        </form>

        <div className="flex flex-wrap gap-2">
          {QUICK_TOPICS.map((topic) => (
            <button
              key={topic.label}
              type="button"
              onClick={() => {
                setSelectedLabel(topic.label);
                setCustomQuery("");
                void loadNews({
                  symbol: topic.symbol,
                  exchange: topic.exchange,
                  query: topic.query,
                });
              }}
              className={`rounded-md px-2.5 py-1 text-[11px] font-mono transition ${
                selectedLabel === topic.label
                  ? "bg-accentBlue text-white"
                  : "bg-canvas hover:bg-elevated text-slate-300 border border-borderSubtle"
              }`}
            >
              {topic.label}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-accentRose/10 border border-accentRose/30 p-4 flex items-start gap-3 text-xs text-rose-200">
          <AlertTriangle className="h-4 w-4 text-accentRose shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Live News Feed Unavailable</p>
            <p className="mt-1 text-rose-300/90">{error}</p>
          </div>
        </div>
      )}

      {/* Sentiment Summary */}
      {data && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="rounded-xl bg-panel border border-borderSubtle p-4">
            <p className="text-xs text-slate-400">Overall Sentiment Bias</p>
            <div className="mt-2 flex items-center gap-2">
              <span
                className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${badgeStyle(
                  data.overall_bias
                )}`}
              >
                {data.overall_bias}
              </span>
              <span className="font-mono text-xs text-slate-300">
                ({data.average_score >= 0 ? "+" : ""}
                {data.average_score.toFixed(3)})
              </span>
            </div>
          </div>

          <div className="rounded-xl bg-panel border border-borderSubtle p-4">
            <p className="text-xs text-slate-400 flex items-center gap-1">
              <TrendingUp className="h-3.5 w-3.5 text-accentEmerald" />
              Bullish Headlines
            </p>
            <p className="text-xl font-semibold text-accentEmerald mt-1 tabular-nums">
              {data.bullish_count} / {data.total_articles}
            </p>
          </div>

          <div className="rounded-xl bg-panel border border-borderSubtle p-4">
            <p className="text-xs text-slate-400">Neutral Headlines</p>
            <p className="text-xl font-semibold text-slate-200 mt-1 tabular-nums">
              {data.neutral_count} / {data.total_articles}
            </p>
          </div>

          <div className="rounded-xl bg-panel border border-borderSubtle p-4">
            <p className="text-xs text-slate-400 flex items-center gap-1">
              <TrendingDown className="h-3.5 w-3.5 text-accentRose" />
              Bearish Headlines
            </p>
            <p className="text-xl font-semibold text-accentRose mt-1 tabular-nums">
              {data.bearish_count} / {data.total_articles}
            </p>
          </div>
        </div>
      )}

      {/* Headlines Feed */}
      {loading ? (
        <div className="rounded-xl bg-panel border border-borderSubtle p-8 text-center text-xs text-slate-400">
          Fetching live headlines and running NLP sentiment scoring...
        </div>
      ) : (
        <div className="space-y-3">
          {(data?.articles ?? []).map((article) => (
            <a
              key={article.id}
              href={article.url}
              target="_blank"
              rel="noopener noreferrer"
              className="block rounded-xl bg-panel hover:bg-elevated/60 border border-borderSubtle p-4 transition"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex-1 min-w-[240px]">
                  <p className="text-sm font-medium text-white leading-snug">
                    {article.headline}
                  </p>
                  <p className="text-xs text-slate-400 mt-1.5 font-mono">
                    {article.source} •{" "}
                    {new Date(article.published_at).toLocaleString()}
                  </p>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${badgeStyle(
                      article.sentiment_label
                    )}`}
                  >
                    {article.sentiment_label} (
                    {article.sentiment_score >= 0 ? "+" : ""}
                    {article.sentiment_score.toFixed(2)})
                  </span>
                  <ExternalLink className="h-3.5 w-3.5 text-slate-500" />
                </div>
              </div>
            </a>
          ))}
        </div>
      )}
    </div>
  );
}
