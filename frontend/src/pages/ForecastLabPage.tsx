import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import axios from "axios";
import {
  AlertTriangle,
  Award,
  BrainCircuit,
  Dna,
  Info,
  Sparkles,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import { ForecastChart } from "../components/charts/ForecastChart";
import {
  fetchForecastHistory,
  fetchStockDna,
  runAiForecast,
} from "../services/api";
import type {
  ForecastComparisonResponse,
  ForecastModelType,
  ModelSelection,
  SavedForecastRunSummary,
} from "../types/forecasting";
import type { ExchangeCode, StockDnaResponse } from "../types/markets";
import { formatMoney } from "../utils/format";

const PRESET_TICKERS: { symbol: string; exchange: ExchangeCode }[] = [
  { symbol: "RELIANCE", exchange: "NSE" },
  { symbol: "TCS", exchange: "NSE" },
  { symbol: "HDFCBANK", exchange: "NSE" },
  { symbol: "AAPL", exchange: "NASDAQ" },
  { symbol: "NVDA", exchange: "NASDAQ" },
  { symbol: "USDINR", exchange: "FOREX" },
  { symbol: "EURUSD", exchange: "FOREX" },
  { symbol: "GBPUSD", exchange: "FOREX" },
];

export function ForecastLabPage() {
  const [searchParams] = useSearchParams();
  const [symbol, setSymbol] = useState<string>(
    searchParams.get("symbol")?.toUpperCase() || "RELIANCE"
  );
  const [exchange, setExchange] = useState<ExchangeCode>(
    (searchParams.get("exchange")?.toUpperCase() as ExchangeCode) || "NSE"
  );
  const [modelSelection, setModelSelection] = useState<ModelSelection>("ALL");
  const [horizonDays, setHorizonDays] = useState<number>(7);
  const [showBacktest, setShowBacktest] = useState<boolean>(true);

  const [result, setResult] = useState<ForecastComparisonResponse | null>(null);
  const [dna, setDna] = useState<StockDnaResponse | null>(null);
  const [selectedModelType, setSelectedModelType] =
    useState<ForecastModelType>("XGBOOST");
  const [historyRuns, setHistoryRuns] = useState<SavedForecastRunSummary[]>([]);
  const [running, setRunning] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadSavedRuns = useCallback(async () => {
    try {
      const runs = await fetchForecastHistory();
      setHistoryRuns(runs);
    } catch {
      setHistoryRuns([]);
    }
  }, []);

  useEffect(() => {
    void loadSavedRuns();
  }, [loadSavedRuns]);

  const executeForecast = async (e?: FormEvent) => {
    if (e) e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const [res, dnaRes] = await Promise.all([
        runAiForecast({
          symbol,
          exchange,
          model_selection: modelSelection,
          horizon_days: horizonDays,
        }),
        fetchStockDna(exchange, symbol).catch(() => null),
      ]);
      setResult(res);
      setDna(dnaRes);
      if (res.models.length > 0) {
        const preferred =
          res.models.find((m) => m.model_type === selectedModelType) ??
          res.models[0];
        setSelectedModelType(preferred.model_type);
      }
      await loadSavedRuns();
    } catch (err) {
      if (axios.isAxiosError(err) && typeof err.response?.data?.detail === "string") {
        setError(err.response.data.detail);
      } else {
        setError("Failed to run ML forecasting pipeline.");
      }
    } finally {
      setRunning(false);
    }
  };

  const activeModelResult =
    result?.models.find((m) => m.model_type === selectedModelType) ??
    result?.models[0] ??
    null;

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-white flex items-center gap-2">
            <BrainCircuit className="h-5 w-5 text-accentCyan" />
            AI Forecasting Lab (RF, XGBoost, ARIMA &amp; LSTM)
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Train &amp; benchmark ML and statistical models on 2 years of verified
            historical OHLCV using chronological walk-forward validation.
          </p>
        </div>
        <Link
          to="/predictions"
          className="inline-flex items-center gap-1.5 rounded-lg bg-panel hover:bg-elevated border border-borderSubtle px-3 py-2 text-xs text-accentCyan"
        >
          <Award className="h-4 w-4" /> Model Leaderboard &amp; Accountability
        </Link>
      </div>

      {/* Disclaimer */}
      <div className="rounded-xl bg-accentAmber/10 border border-accentAmber/30 px-4 py-3 flex items-start gap-2.5 text-xs text-amber-100">
        <Info className="h-4 w-4 text-accentAmber shrink-0 mt-0.5" />
        <span>
          <strong>Analytical Disclaimer:</strong> Forecasts are probabilistic
          statistical projections with 95% empirical confidence cones—not
          guaranteed prices or investment advice.
        </span>
      </div>

      {/* Controls */}
      <form
        onSubmit={executeForecast}
        className="rounded-xl bg-panel border border-borderSubtle p-5 space-y-4"
      >
        <div className="flex flex-wrap gap-1.5">
          {PRESET_TICKERS.map((p) => (
            <button
              key={`${p.exchange}-${p.symbol}`}
              type="button"
              onClick={() => {
                setSymbol(p.symbol);
                setExchange(p.exchange);
              }}
              className={`rounded-md px-2.5 py-1 text-[11px] font-mono transition ${
                symbol === p.symbol && exchange === p.exchange
                  ? "bg-accentBlue text-white"
                  : "bg-canvas hover:bg-elevated text-slate-300 border border-borderSubtle"
              }`}
            >
              {p.symbol}.{p.exchange}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              Ticker Symbol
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
              <option value="NSE">NSE (India)</option>
              <option value="BSE">BSE (India)</option>
              <option value="NASDAQ">NASDAQ (US)</option>
              <option value="NYSE">NYSE (US)</option>
              <option value="INDEX">Global Indices</option>
              <option value="CRYPTO">Crypto</option>
              <option value="FOREX">FOREX (Currencies)</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              ML &amp; Statistical Model(s)
            </label>
            <select
              value={modelSelection}
              onChange={(e) =>
                setModelSelection(e.target.value as ModelSelection)
              }
              className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white"
            >
              <option value="ALL">Compare All 4 (RF + XGB + ARIMA + LSTM)</option>
              <option value="RANDOM_FOREST">Random Forest Only</option>
              <option value="XGBOOST">XGBoost Only</option>
              <option value="ARIMA">ARIMA (Statsmodels)</option>
              <option value="LSTM">TensorFlow LSTM Only</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              Forecast Horizon
            </label>
            <select
              value={horizonDays}
              onChange={(e) => setHorizonDays(Number(e.target.value))}
              className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white"
            >
              <option value={1}>1-Day Next Session</option>
              <option value={7}>7 Trading Days</option>
              <option value={14}>14 Trading Days</option>
              <option value={30}>30 Trading Days</option>
            </select>
          </div>

          <button
            type="submit"
            disabled={running}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-accentBlue to-accentCyan hover:opacity-95 px-4 py-2 text-xs font-semibold text-white transition disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            {running ? "Training Models..." : "Run AI Forecast"}
          </button>
        </div>
      </form>

      {error && (
        <div className="rounded-xl bg-accentRose/10 border border-accentRose/30 p-4 flex items-start gap-3 text-xs text-rose-200">
          <AlertTriangle className="h-4 w-4 text-accentRose shrink-0 mt-0.5" />
          <span>{error}</span>
          {/* Explainable AI & Stock DNA Panel */}
          {dna && (
            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                  <Dna className="h-4 w-4 text-accentCyan" />
                  Explainable AI Drivers &amp; Stock DNA ({dna.symbol})
                </h3>
                <span className="text-[11px] font-mono text-slate-400">
                  Risk: <strong className="text-accentCyan">{dna.dna_scores.risk_classification}</strong> • Momentum: {dna.dna_scores.momentum_score}/100 • Vol Risk: {dna.dna_scores.volatility_risk_score}/100
                </span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {dna.xai_drivers.map((d) => (
                  <div
                    key={d.factor}
                    className="rounded-lg bg-canvas border border-borderSubtle p-3 flex items-center justify-between gap-3 text-xs"
                  >
                    <div>
                      <div className="font-semibold text-white">{d.factor}</div>
                      <div className="text-[11px] text-slate-400">{d.raw_value}</div>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-mono font-semibold shrink-0 ${
                        d.impact === "BULLISH"
                          ? "bg-accentEmerald/20 text-accentEmerald"
                          : d.impact === "BEARISH"
                            ? "bg-accentRose/20 text-accentRose"
                            : "bg-elevated text-slate-300"
                      }`}
                    >
                      {d.impact}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Results */}
      {result && activeModelResult && (
        <div className="space-y-5">
          {/* Model Comparison Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {result.models.map((m) => {
              const selected = m.model_type === activeModelResult.model_type;
              const isPos = m.projected_change_pct >= 0;
              return (
                <button
                  key={m.run_id}
                  type="button"
                  onClick={() => setSelectedModelType(m.model_type)}
                  className={`text-left rounded-xl border p-4 transition ${
                    selected
                      ? "bg-accentBlue/15 border-accentBlue"
                      : "bg-panel border-borderSubtle hover:bg-elevated/50"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-semibold text-white">
                      {m.model_type}
                    </span>
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        m.signal_bias === "BULLISH"
                          ? "bg-accentEmerald/15 text-accentEmerald"
                          : m.signal_bias === "BEARISH"
                            ? "bg-accentRose/15 text-accentRose"
                            : "bg-slate-800 text-slate-300"
                      }`}
                    >
                      {isPos ? (
                        <TrendingUp className="h-3 w-3" />
                      ) : (
                        <TrendingDown className="h-3 w-3" />
                      )}
                      {m.signal_bias}
                    </span>
                  </div>

                  <p className="text-xl font-semibold text-white tabular-nums mt-2">
                    {formatMoney(m.projected_end_price, result.currency)}
                  </p>
                  <p
                    className={`text-xs font-mono ${
                      isPos ? "text-accentEmerald" : "text-accentRose"
                    }`}
                  >
                    {isPos ? "+" : ""}
                    {m.projected_change_pct.toFixed(2)}% in {result.horizon_days}d
                    (from {formatMoney(result.last_close, result.currency)})
                  </p>

                  {m.bullish_probability !== undefined && (
                    <div className="mt-2.5 text-[10px] font-mono space-y-1">
                      <div className="flex justify-between text-slate-400">
                        <span className="text-accentEmerald">
                          Bullish {m.bullish_probability.toFixed(1)}%
                        </span>
                        <span className="text-accentRose">
                          Bearish {(m.bearish_probability ?? 50).toFixed(1)}%
                        </span>
                      </div>
                      <div className="h-1.5 rounded-full bg-accentRose/50 overflow-hidden">
                        <div
                          className="h-full bg-accentEmerald"
                          style={{ width: `${m.bullish_probability}%` }}
                        />
                      </div>
                    </div>
                  )}

                  <div className="mt-3 pt-3 border-t border-borderSubtle grid grid-cols-3 gap-2 text-[11px] font-mono text-slate-400">
                    <div>
                      <p>MAE / RMSE</p>
                      <p className="text-slate-200">
                        {m.metrics.mae.toFixed(2)} / {m.metrics.rmse.toFixed(2)}
                      </p>
                    </div>
                    <div>
                      <p>MAPE / Vol</p>
                      <p className="text-slate-200">
                        {m.metrics.mape.toFixed(2)}% / {m.volatility_estimate ?? "—"}%
                      </p>
                    </div>
                    <div>
                      <p>Dir Acc</p>
                      <p className="text-accentCyan">
                        {m.metrics.directional_accuracy.toFixed(1)}%
                      </p>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Forecast Overlay Chart */}
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-medium text-slate-200">
                {result.symbol} ({result.exchange}) —{" "}
                <span className="font-mono text-accentCyan">
                  {activeModelResult.model_type}
                </span>{" "}
                Trajectory &amp; 95% Confidence Band ({result.source})
              </span>
              <label className="inline-flex items-center gap-2 text-slate-300">
                <input
                  type="checkbox"
                  checked={showBacktest}
                  onChange={(e) => setShowBacktest(e.target.checked)}
                />
                Show Validation Backtest Curve
              </label>
            </div>

            <ForecastChart
              history={result.recent_history}
              lastBarTime={result.last_bar_time}
              lastClose={result.last_close}
              selectedModel={activeModelResult}
              showBacktest={showBacktest}
            />
          </div>

          {/* Forecast Table + Feature Importance */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="rounded-xl bg-panel border border-borderSubtle overflow-hidden">
              <div className="px-4 py-3 border-b border-borderSubtle text-xs font-semibold text-white">
                Daily Target Schedule ({activeModelResult.model_type})
              </div>
              <table className="w-full text-left text-xs">
                <thead className="bg-elevated/60 text-slate-400 uppercase text-[10px]">
                  <tr>
                    <th className="px-4 py-2">Day</th>
                    <th className="px-4 py-2">Date (UTC)</th>
                    <th className="px-4 py-2 text-right">Lower 95%</th>
                    <th className="px-4 py-2 text-right">Forecast</th>
                    <th className="px-4 py-2 text-right">Upper 95%</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-borderSubtle font-mono tabular-nums">
                  {activeModelResult.predictions.map((p) => (
                    <tr key={p.step}>
                      <td className="px-4 py-2 text-slate-400">+{p.step}</td>
                      <td className="px-4 py-2 text-slate-300">{p.date_str}</td>
                      <td className="px-4 py-2 text-right text-accentRose">
                        {formatMoney(p.lower_bound, result.currency)}
                      </td>
                      <td className="px-4 py-2 text-right font-semibold text-accentCyan">
                        {formatMoney(p.predicted_price, result.currency)}
                      </td>
                      <td className="px-4 py-2 text-right text-accentEmerald">
                        {formatMoney(p.upper_bound, result.currency)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
              <h3 className="text-xs font-semibold text-white">
                Top Feature Drivers ({activeModelResult.model_type})
              </h3>
              {activeModelResult.feature_importances.length === 0 ? (
                <p className="text-xs text-slate-400">
                  Sequence-based LSTM learns temporal representations across 20-day
                  lookback windows rather than scalar tree split importance. Select
                  Random Forest or XGBoost to inspect scalar indicator weights.
                </p>
              ) : (
                <div className="space-y-2">
                  {activeModelResult.feature_importances.map((fi) => (
                    <div key={fi.feature} className="space-y-1">
                      <div className="flex justify-between text-[11px] font-mono">
                        <span className="text-slate-300">{fi.feature}</span>
                        <span className="text-accentCyan">
                          {(fi.importance * 100).toFixed(1)}%
                        </span>
                      </div>
                      <div className="h-1.5 w-full rounded-full bg-canvas overflow-hidden">
                        <div
                          className="h-full rounded-full bg-accentBlue"
                          style={{
                            width: `${Math.min(100, fi.importance * 350)}%`,
                          }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
          {/* Explainable AI & Stock DNA Panel */}
          {dna && (
            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                  <Dna className="h-4 w-4 text-accentCyan" />
                  Explainable AI Drivers &amp; Stock DNA ({dna.symbol})
                </h3>
                <span className="text-[11px] font-mono text-slate-400">
                  Risk: <strong className="text-accentCyan">{dna.dna_scores.risk_classification}</strong> • Momentum: {dna.dna_scores.momentum_score}/100 • Vol Risk: {dna.dna_scores.volatility_risk_score}/100
                </span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {dna.xai_drivers.map((d) => (
                  <div
                    key={d.factor}
                    className="rounded-lg bg-canvas border border-borderSubtle p-3 flex items-center justify-between gap-3 text-xs"
                  >
                    <div>
                      <div className="font-semibold text-white">{d.factor}</div>
                      <div className="text-[11px] text-slate-400">{d.raw_value}</div>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-mono font-semibold shrink-0 ${
                        d.impact === "BULLISH"
                          ? "bg-accentEmerald/20 text-accentEmerald"
                          : d.impact === "BEARISH"
                            ? "bg-accentRose/20 text-accentRose"
                            : "bg-elevated text-slate-300"
                      }`}
                    >
                      {d.impact}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Saved Runs Log */}
      {historyRuns.length > 0 && (
        <div className="rounded-xl bg-panel border border-borderSubtle overflow-hidden">
          <div className="px-4 py-3 border-b border-borderSubtle text-xs font-semibold text-white">
            Recent Persisted Forecast Runs
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-elevated/60 text-slate-400 uppercase text-[10px]">
                <tr>
                  <th className="px-4 py-2">Symbol</th>
                  <th className="px-4 py-2">Model</th>
                  <th className="px-4 py-2 text-right">Horizon</th>
                  <th className="px-4 py-2 text-right">RMSE</th>
                  <th className="px-4 py-2 text-right">Dir Acc</th>
                  <th className="px-4 py-2 text-right">Run Time (UTC)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle font-mono">
                {historyRuns.slice(0, 9).map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-2 text-white">
                      {r.symbol}.{r.exchange}
                    </td>
                    <td className="px-4 py-2 text-accentCyan">{r.model_type}</td>
                    <td className="px-4 py-2 text-right">{r.horizon_days}d</td>
                    <td className="px-4 py-2 text-right">
                      {Number(r.metrics.rmse).toFixed(2)}
                    </td>
                    <td className="px-4 py-2 text-right">
                      {Number(r.metrics.directional_accuracy).toFixed(1)}%
                    </td>
                    <td className="px-4 py-2 text-right text-slate-400">
                      {new Date(r.created_at)
                        .toISOString()
                        .replace("T", " ")
                        .slice(0, 19)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {/* Explainable AI & Stock DNA Panel */}
          {dna && (
            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                  <Dna className="h-4 w-4 text-accentCyan" />
                  Explainable AI Drivers &amp; Stock DNA ({dna.symbol})
                </h3>
                <span className="text-[11px] font-mono text-slate-400">
                  Risk: <strong className="text-accentCyan">{dna.dna_scores.risk_classification}</strong> • Momentum: {dna.dna_scores.momentum_score}/100 • Vol Risk: {dna.dna_scores.volatility_risk_score}/100
                </span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {dna.xai_drivers.map((d) => (
                  <div
                    key={d.factor}
                    className="rounded-lg bg-canvas border border-borderSubtle p-3 flex items-center justify-between gap-3 text-xs"
                  >
                    <div>
                      <div className="font-semibold text-white">{d.factor}</div>
                      <div className="text-[11px] text-slate-400">{d.raw_value}</div>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-mono font-semibold shrink-0 ${
                        d.impact === "BULLISH"
                          ? "bg-accentEmerald/20 text-accentEmerald"
                          : d.impact === "BEARISH"
                            ? "bg-accentRose/20 text-accentRose"
                            : "bg-elevated text-slate-300"
                      }`}
                    >
                      {d.impact}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
