import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  BrainCircuit,
  Briefcase,
  Dna,
  FileText,
  Newspaper,
  Printer,
  Shield,
} from "lucide-react";
import {
  CandlestickChart,
  type ActiveIndicators,
} from "../components/charts/CandlestickChart";
import { SkeletonCard } from "../components/common/SkeletonCard";
import { fetchStockDetail } from "../services/api";
import type { ExchangeCode, StockDetailResponse } from "../types/markets";
import { formatMoney } from "../utils/format";

type DetailTab = "CHART" | "FUNDAMENTALS" | "DNA" | "FORECASTS" | "NEWS";

export function StockDetailPage() {
  const { exchange = "NSE", symbol = "RELIANCE" } = useParams();
  const navigate = useNavigate();
  const ex = exchange.toUpperCase() as ExchangeCode;
  const sym = symbol.toUpperCase();

  const [detail, setDetail] = useState<StockDetailResponse | null>(null);
  const [tab, setTab] = useState<DetailTab>("CHART");
  const [period, setPeriod] = useState("6mo");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [activeIndicators] = useState<ActiveIndicators>({
    sma20: true,
    sma50: true,
    ema12: false,
    ema26: false,
    bollinger: true,
    vwap: false,
    rsi14: true,
    macd: true,
    fibonacci: false,
    supportResistance: true,
    maCrossovers: true,
  });

  const loadDetail = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchStockDetail(ex, sym, "1d", period);
      setDetail(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load stock detail.");
    } finally {
      setLoading(false);
    }
  }, [ex, sym, period]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  if (loading && !detail) {
    return (
      <div className="max-w-7xl mx-auto space-y-4">
        <SkeletonCard rows={3} />
        <SkeletonCard rows={6} />
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="max-w-4xl mx-auto space-y-4">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="inline-flex items-center gap-1.5 text-xs text-slate-300 hover:text-white"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back
        </button>
        <div className="rounded-xl bg-accentRose/15 border border-accentRose/40 p-4 text-xs text-rose-200">
          {error ?? "Instrument not found."}
        </div>
      </div>
    );
  }

  const { quote, history, fundamentals, financials, recent_news, forecast_history, stock_dna } = detail;
  const up = quote.change >= 0;

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <button
            type="button"
            onClick={() => navigate("/dashboard")}
            className="inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-white mb-2 no-print"
          >
            <ArrowLeft className="h-3 w-3" /> Dashboard
          </button>
          <h2 className="text-2xl font-bold text-white flex flex-wrap items-center gap-2.5">
            <span>{quote.symbol}</span>
            <span className="rounded bg-panel border border-borderSubtle px-2 py-0.5 text-xs font-mono text-accentCyan">
              {quote.exchange}
            </span>
            <span className="text-sm font-normal text-slate-400">{quote.name}</span>
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            {quote.sector ?? "Market Instrument"} • {quote.source} ({quote.feed_type}) • Status: {quote.market_status}
          </p>
        </div>

        <div className="text-right font-mono">
          <div className="text-2xl font-bold text-white tabular-nums">
            {formatMoney(quote.last_price, quote.currency)}
          </div>
          <div className={`text-xs ${up ? "text-accentEmerald" : "text-accentRose"}`}>
            {up ? "+" : ""}
            {quote.change.toFixed(2)} ({up ? "+" : ""}
            {quote.change_percent.toFixed(2)}%)
          </div>
        </div>
      </div>

      {/* Key Metrics Strip & Actions */}
      <div className="rounded-xl bg-panel border border-borderSubtle p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-4 text-xs font-mono flex-1">
          <div>
            <span className="text-slate-400 block text-[11px]">Day H / L</span>
            <span className="text-white">
              {quote.day_high ?? "—"} / {quote.day_low ?? "—"}
            </span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">52W H / L</span>
            <span className="text-white">
              {quote.fifty_two_week_high ?? "—"} / {quote.fifty_two_week_low ?? "—"}
            </span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">Volume</span>
            <span className="text-white">
              {quote.volume !== null ? quote.volume.toLocaleString() : "—"}
            </span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">1Y Volatility</span>
            <span className="text-white">
              {stock_dna ? `${stock_dna.historical_behavior.annualized_volatility_pct}%` : "—"}
            </span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">Risk Class</span>
            <span className="text-accentCyan font-semibold">
              {stock_dna ? stock_dna.dna_scores.risk_classification : "—"}
            </span>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 no-print">
          <button
            type="button"
            onClick={() => navigate(`/trading?symbol=${quote.symbol}&exchange=${quote.exchange}`)}
            className="inline-flex items-center gap-1 rounded-lg bg-accentBlue hover:bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white"
          >
            <Briefcase className="h-3.5 w-3.5" /> Trade
          </button>
          <button
            type="button"
            onClick={() => navigate(`/ai?symbol=${quote.symbol}&exchange=${quote.exchange}`)}
            className="inline-flex items-center gap-1 rounded-lg bg-elevated hover:bg-borderSubtle border border-borderSubtle px-3 py-1.5 text-xs text-slate-200"
          >
            <BrainCircuit className="h-3.5 w-3.5 text-accentCyan" /> Forecast
          </button>
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-1 rounded-lg bg-canvas border border-borderSubtle px-3 py-1.5 text-xs text-slate-200"
          >
            <Printer className="h-3.5 w-3.5" /> Research Report (PDF)
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-borderSubtle pb-2 no-print">
        {(
          [
            { id: "CHART", label: "Interactive Chart & OHLC" },
            { id: "DNA", label: "Explainable AI & Stock DNA" },
            { id: "FUNDAMENTALS", label: "Fundamentals & Statements" },
            { id: "FORECASTS", label: "Historical AI Accuracy" },
            { id: "NEWS", label: "News & Sentiment" },
          ] as const
        ).map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              tab === t.id
                ? "bg-accentBlue text-white"
                : "bg-panel text-slate-300 border border-borderSubtle hover:bg-elevated"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {tab === "CHART" && (
        <div className="space-y-4">
          <div className="flex items-center gap-2 no-print">
            {["1mo", "3mo", "6mo", "1y", "2y"].map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => setPeriod(p)}
                className={`rounded px-2.5 py-1 text-xs font-mono ${
                  period === p
                    ? "bg-accentBlue text-white"
                    : "bg-panel border border-borderSubtle text-slate-300"
                }`}
              >
                {p}
              </button>
            ))}
          </div>
          <CandlestickChart
            candles={history.candles}
            indicators={history.indicators}
            activeIndicators={activeIndicators}
          />
          <div className="rounded-xl bg-panel border border-borderSubtle p-4 overflow-x-auto">
            <h4 className="text-xs font-semibold text-white mb-2">
              Recent OHLCV Bars (Last 10 Sessions)
            </h4>
            <table className="w-full text-xs font-mono">
              <thead>
                <tr className="text-left text-slate-400 border-b border-borderSubtle">
                  <th className="py-1.5">Date</th>
                  <th className="py-1.5 text-right">Open</th>
                  <th className="py-1.5 text-right">High</th>
                  <th className="py-1.5 text-right">Low</th>
                  <th className="py-1.5 text-right">Close</th>
                  <th className="py-1.5 text-right">Volume</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle/40">
                {history.candles
                  .slice(-10)
                  .reverse()
                  .map((bar) => (
                    <tr key={bar.time}>
                      <td className="py-1.5 text-slate-300">
                        {new Date(bar.time * 1000).toISOString().slice(0, 10)}
                      </td>
                      <td className="py-1.5 text-right">{bar.open.toFixed(2)}</td>
                      <td className="py-1.5 text-right">{bar.high.toFixed(2)}</td>
                      <td className="py-1.5 text-right">{bar.low.toFixed(2)}</td>
                      <td className="py-1.5 text-right font-semibold text-white">
                        {bar.close.toFixed(2)}
                      </td>
                      <td className="py-1.5 text-right text-slate-400">
                        {bar.volume.toLocaleString()}
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "DNA" && (
        <div className="space-y-4">
          {!stock_dna ? (
            <div className="rounded-xl bg-panel border border-borderSubtle p-5 text-xs text-slate-400">
              Stock DNA could not be computed due to insufficient historical bars.
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {[
                  {
                    label: "Momentum Score",
                    val: stock_dna.dna_scores.momentum_score,
                    note: stock_dna.methodology.momentum_formula,
                  },
                  {
                    label: "Volatility Risk Score",
                    val: stock_dna.dna_scores.volatility_risk_score,
                    note: stock_dna.methodology.volatility_formula,
                  },
                  {
                    label: "Growth Score",
                    val: stock_dna.dna_scores.growth_score,
                    note: stock_dna.methodology.growth_formula,
                  },
                  {
                    label: "Financial Health",
                    val: stock_dna.dna_scores.financial_health_score,
                    note: stock_dna.methodology.health_formula,
                  },
                ].map((pillar) => (
                  <div
                    key={pillar.label}
                    className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-2"
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-white flex items-center gap-1.5">
                        <Dna className="h-3.5 w-3.5 text-accentCyan" />
                        {pillar.label}
                      </span>
                      <span className="font-mono font-bold text-accentCyan">
                        {pillar.val !== null ? `${pillar.val}/100` : "Unavailable"}
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-canvas overflow-hidden">
                      <div
                        className="h-full bg-gradient-to-r from-accentBlue to-accentCyan"
                        style={{ width: `${pillar.val ?? 0}%` }}
                      />
                    </div>
                    <p className="text-[11px] text-slate-400">{pillar.note}</p>
                  </div>
                ))}
              </div>

              <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
                <h4 className="text-sm font-semibold text-white flex items-center gap-2">
                  <Shield className="h-4 w-4 text-accentBlue" />
                  Explainable AI Feature Drivers
                </h4>
                <div className="space-y-2">
                  {stock_dna.xai_drivers.map((drv) => (
                    <div
                      key={drv.factor}
                      className="rounded-lg bg-canvas border border-borderSubtle p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
                    >
                      <div>
                        <div className="font-semibold text-white">{drv.factor}</div>
                        <div className="text-[11px] text-slate-400 mt-0.5">
                          {drv.explanation}
                        </div>
                      </div>
                      <div className="flex items-center gap-3 shrink-0 font-mono">
                        <span className="text-slate-300">{drv.raw_value}</span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                            drv.impact === "BULLISH"
                              ? "bg-accentEmerald/20 text-accentEmerald"
                              : drv.impact === "BEARISH"
                                ? "bg-accentRose/20 text-accentRose"
                                : "bg-elevated text-slate-300"
                          }`}
                        >
                          {drv.impact} ({drv.contribution_score >= 0 ? "+" : ""}
                          {drv.contribution_score})
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {tab === "FUNDAMENTALS" && (
        <div className="space-y-4">
          {!fundamentals.available ? (
            <div className="rounded-xl bg-panel border border-borderSubtle p-5 text-xs text-slate-300">
              <strong>Fundamental Data Unavailable:</strong>{" "}
              {fundamentals.unavailable_reason ??
                "Upstream corporate statements did not return fundamental figures for this instrument. No estimates have been fabricated."}
            </div>
          ) : (
            <>
              <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-2">
                <h4 className="text-sm font-semibold text-white flex items-center gap-2">
                  <FileText className="h-4 w-4 text-accentCyan" />
                  Company Overview ({fundamentals.sector} • {fundamentals.industry})
                </h4>
                <p className="text-xs text-slate-300 leading-relaxed">
                  {fundamentals.long_business_summary ?? "No corporate description provided."}
                </p>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 text-xs font-mono">
                  <div>Trailing P/E: {fundamentals.trailing_pe?.toFixed(2) ?? "—"}</div>
                  <div>Forward P/E: {fundamentals.forward_pe?.toFixed(2) ?? "—"}</div>
                  <div>P/B Ratio: {fundamentals.price_to_book?.toFixed(2) ?? "—"}</div>
                  <div>ROE: {fundamentals.roe ? `${(fundamentals.roe * 100).toFixed(1)}%` : "—"}</div>
                  <div>Profit Margin: {fundamentals.profit_margin ? `${(fundamentals.profit_margin * 100).toFixed(1)}%` : "—"}</div>
                  <div>Debt/Equity: {fundamentals.debt_to_equity?.toFixed(1) ?? "—"}</div>
                  <div>Beta: {fundamentals.beta?.toFixed(2) ?? "—"}</div>
                  <div>Target Price: {fundamentals.target_mean_price ?? "—"}</div>
                </div>
              </div>

              {financials.length > 0 && (
                <div className="rounded-xl bg-panel border border-borderSubtle p-4 overflow-x-auto">
                  <h4 className="text-xs font-semibold text-white mb-2">
                    Annual Financial Statements ({fundamentals.source})
                  </h4>
                  <table className="w-full text-xs font-mono">
                    <thead>
                      <tr className="text-left text-slate-400 border-b border-borderSubtle">
                        <th className="py-1.5">Period End</th>
                        <th className="py-1.5 text-right">Revenue</th>
                        <th className="py-1.5 text-right">Gross Profit</th>
                        <th className="py-1.5 text-right">Operating Inc</th>
                        <th className="py-1.5 text-right">Net Income</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-borderSubtle/40">
                      {financials.map((f) => (
                        <tr key={f.period_end}>
                          <td className="py-1.5">{f.period_end}</td>
                          <td className="py-1.5 text-right">
                            {f.total_revenue?.toLocaleString() ?? "—"}
                          </td>
                          <td className="py-1.5 text-right">
                            {f.gross_profit?.toLocaleString() ?? "—"}
                          </td>
                          <td className="py-1.5 text-right">
                            {f.operating_income?.toLocaleString() ?? "—"}
                          </td>
                          <td className="py-1.5 text-right font-semibold text-white">
                            {f.net_income?.toLocaleString() ?? "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {tab === "FORECASTS" && (
        <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h4 className="text-sm font-semibold text-white">
              Recorded Forecast Runs for {quote.symbol}
            </h4>
            <button
              type="button"
              onClick={() => navigate(`/ai?symbol=${quote.symbol}&exchange=${quote.exchange}`)}
              className="text-xs text-accentCyan hover:underline"
            >
              Run New Forecast &rarr;
            </button>
          </div>
          {forecast_history.length === 0 ? (
            <p className="text-xs text-slate-400">
              No forecast runs recorded yet for this ticker. Open AI Forecasting Lab to run Random Forest, XGBoost, ARIMA, and LSTM models.
            </p>
          ) : (
            <div className="space-y-2 text-xs font-mono">
              {forecast_history.map((fh) => {
                const metrics = (fh.metrics as Record<string, number>) ?? {};
                return (
                  <div
                    key={String(fh.id)}
                    className="rounded-lg bg-canvas border border-borderSubtle p-3 flex flex-wrap justify-between gap-2"
                  >
                    <span className="font-semibold text-white">
                      {String(fh.model_type)} ({String(fh.horizon_days)}d)
                    </span>
                    <span className="text-slate-300">
                      RMSE: {metrics.rmse ?? "—"} | MAPE: {metrics.mape ?? "—"}% | Dir Acc: {metrics.directional_accuracy ?? "—"}%
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {tab === "NEWS" && (
        <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
          <h4 className="text-sm font-semibold text-white flex items-center gap-2">
            <Newspaper className="h-4 w-4 text-accentCyan" />
            Verified News &amp; VADER Sentiment
          </h4>
          {recent_news.length === 0 ? (
            <p className="text-xs text-slate-400">
              No verified ticker headlines returned recently for {quote.symbol}.
            </p>
          ) : (
            <div className="space-y-2">
              {recent_news.map((art, idx) => (
                <a
                  key={idx}
                  href={String(art.url)}
                  target="_blank"
                  rel="noreferrer"
                  className="block rounded-lg bg-canvas hover:bg-elevated border border-borderSubtle p-3 transition"
                >
                  <div className="flex items-start justify-between gap-3">
                    <span className="text-xs font-medium text-white">
                      {String(art.headline)}
                    </span>
                    <span className="rounded px-2 py-0.5 text-[10px] font-mono bg-panel border border-borderSubtle text-accentCyan shrink-0">
                      {String(art.sentiment_label)}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-400 mt-1">
                    {String(art.source)} • {new Date(String(art.published_at)).toLocaleString()}
                  </div>
                </a>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
