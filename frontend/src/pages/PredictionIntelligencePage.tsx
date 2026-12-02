import { useCallback, useEffect, useState } from "react";
import { Award, CheckCircle2, Clock, RefreshCw } from "lucide-react";
import { SkeletonCard } from "../components/common/SkeletonCard";
import { useToast } from "../context/ToastContext";
import {
  fetchForecastAccountability,
  triggerEvaluateForecasts,
} from "../services/api";
import type { PredictionAccountabilityResponse } from "../types/forecasting";

export function PredictionIntelligencePage() {
  const { notify } = useToast();
  const [data, setData] = useState<PredictionAccountabilityResponse | null>(null);
  const [symbolFilter, setSymbolFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [evaluating, setEvaluating] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetchForecastAccountability(
        symbolFilter.trim() || undefined,
        true
      );
      setData(res);
    } catch {
      notify("Failed to load Prediction Accountability ledger.", "error");
    } finally {
      setLoading(false);
    }
  }, [symbolFilter, notify]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleEvaluate = async () => {
    setEvaluating(true);
    try {
      const res = await triggerEvaluateForecasts();
      notify(`Evaluated ${res.evaluated_count} mature forecast(s) against market closes.`, "success");
      await loadData();
    } catch {
      notify("Evaluation failed.", "error");
    } finally {
      setEvaluating(false);
    }
  };

  if (loading && !data) {
    return (
      <div className="max-w-7xl mx-auto space-y-4">
        <SkeletonCard rows={3} />
        <SkeletonCard rows={5} />
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
            <Award className="h-5 w-5 text-accentCyan" />
            Prediction Intelligence &amp; Accountability Ledger
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Immutable forecast archive comparing stored ML/ARIMA projections against realized market closes. Historical forecasts are never overwritten.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={symbolFilter}
            onChange={(e) => setSymbolFilter(e.target.value.toUpperCase())}
            placeholder="Filter ticker..."
            className="w-32 rounded-lg bg-panel border border-borderSubtle px-3 py-1.5 text-xs font-mono text-white"
          />
          <button
            type="button"
            onClick={() => void handleEvaluate()}
            disabled={evaluating}
            className="inline-flex items-center gap-1.5 rounded-lg bg-accentBlue hover:bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${evaluating ? "animate-spin" : ""}`} />
            Evaluate Mature Forecasts
          </button>
        </div>
      </div>

      {data && (
        <>
          {/* Model Accuracy Leaderboard */}
          <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
            <h3 className="text-sm font-semibold text-white">
              Forecast Accuracy Leaderboard (Across Stored Runs)
            </h3>
            {data.leaderboard.length === 0 ? (
              <p className="text-xs text-slate-400 py-3">
                No forecasts generated yet. Visit AI Forecasting Lab to run Random Forest, XGBoost, ARIMA, and LSTM forecasts.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-slate-400 border-b border-borderSubtle">
                      <th className="py-2">Model</th>
                      <th className="py-2 text-right">Runs</th>
                      <th className="py-2 text-right">Evaluated / Pending</th>
                      <th className="py-2 text-right">Avg MAE</th>
                      <th className="py-2 text-right">Avg RMSE</th>
                      <th className="py-2 text-right">Avg MAPE</th>
                      <th className="py-2 text-right">Walk-Forward Dir Acc</th>
                      <th className="py-2 text-right">Realized Hit Rate</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-borderSubtle/50 font-mono">
                    {data.leaderboard.map((row) => (
                      <tr key={row.model_type}>
                        <td className="py-2.5 font-semibold text-accentCyan">
                          {row.model_type}
                        </td>
                        <td className="py-2.5 text-right">{row.total_runs}</td>
                        <td className="py-2.5 text-right">
                          {row.evaluated_runs} / {row.pending_runs}
                        </td>
                        <td className="py-2.5 text-right">{row.avg_mae ?? "—"}</td>
                        <td className="py-2.5 text-right">{row.avg_rmse ?? "—"}</td>
                        <td className="py-2.5 text-right">
                          {row.avg_mape !== null ? `${row.avg_mape}%` : "—"}
                        </td>
                        <td className="py-2.5 text-right text-accentEmerald">
                          {row.avg_directional_accuracy !== null
                            ? `${row.avg_directional_accuracy}%`
                            : "—"}
                        </td>
                        <td className="py-2.5 text-right">
                          {row.realized_hit_rate_pct !== null
                            ? `${row.realized_hit_rate_pct}%`
                            : "Pending horizon"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Best Model by Stock & Best Model by Horizon */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-2.5">
              <h3 className="text-sm font-semibold text-white">Best Model by Stock</h3>
              {data.best_by_stock.length === 0 ? (
                <p className="text-xs text-slate-400">Run forecasts across stocks to rank winners.</p>
              ) : (
                <div className="space-y-2 text-xs font-mono">
                  {data.best_by_stock.map((b) => (
                    <div
                      key={b.slice_key}
                      className="flex items-center justify-between rounded-lg bg-canvas border border-borderSubtle p-2.5"
                    >
                      <span className="font-semibold text-white">{b.slice_key}</span>
                      <span className="text-accentCyan">{b.best_model}</span>
                      <span className="text-slate-300">
                        MAPE {b.avg_mape}% • Dir {b.directional_accuracy}% ({b.run_count} runs)
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-2.5">
              <h3 className="text-sm font-semibold text-white">Best Model by Horizon</h3>
              {data.best_by_horizon.length === 0 ? (
                <p className="text-xs text-slate-400">Run forecasts across 1d/7d/30d horizons to rank winners.</p>
              ) : (
                <div className="space-y-2 text-xs font-mono">
                  {data.best_by_horizon.map((b) => (
                    <div
                      key={b.slice_key}
                      className="flex items-center justify-between rounded-lg bg-canvas border border-borderSubtle p-2.5"
                    >
                      <span className="font-semibold text-white">{b.slice_key}</span>
                      <span className="text-accentCyan">{b.best_model}</span>
                      <span className="text-slate-300">
                        MAPE {b.avg_mape}% • Dir {b.directional_accuracy}%
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Immutable Accountability Ledger */}
          <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3 overflow-x-auto">
            <h3 className="text-sm font-semibold text-white">
              Recorded Prediction Log (Actual vs Predicted)
            </h3>
            {data.evaluations.length === 0 ? (
              <p className="text-xs text-slate-400">No forecast records stored yet.</p>
            ) : (
              <table className="w-full text-xs font-mono">
                <thead>
                  <tr className="text-left text-slate-400 border-b border-borderSubtle">
                    <th className="py-2">Symbol</th>
                    <th className="py-2">Model</th>
                    <th className="py-2">Target Date</th>
                    <th className="py-2 text-right">Ref Price</th>
                    <th className="py-2 text-right">Predicted</th>
                    <th className="py-2 text-right">Actual Close</th>
                    <th className="py-2 text-right">Error %</th>
                    <th className="py-2 text-right">Status / Direction</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-borderSubtle/50">
                  {data.evaluations.slice(0, 40).map((ev) => (
                    <tr key={ev.id}>
                      <td className="py-2 text-white">
                        {ev.symbol}.{ev.exchange}
                      </td>
                      <td className="py-2 text-accentCyan">{ev.model_type}</td>
                      <td className="py-2 text-slate-300">
                        {new Date(ev.target_date).toISOString().slice(0, 10)} ({ev.horizon_days}d)
                      </td>
                      <td className="py-2 text-right">{ev.reference_price.toFixed(2)}</td>
                      <td className="py-2 text-right text-accentBlue">
                        {ev.predicted_price.toFixed(2)}
                      </td>
                      <td className="py-2 text-right text-white">
                        {ev.actual_price !== null ? ev.actual_price.toFixed(2) : "—"}
                      </td>
                      <td className="py-2 text-right">
                        {ev.pct_error !== null ? `${ev.pct_error.toFixed(2)}%` : "—"}
                      </td>
                      <td className="py-2 text-right">
                        {ev.status === "EVALUATED" ? (
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] ${
                              ev.direction_correct
                                ? "bg-accentEmerald/20 text-accentEmerald"
                                : "bg-accentRose/20 text-accentRose"
                            }`}
                          >
                            <CheckCircle2 className="h-3 w-3" />
                            {ev.direction_correct ? "HIT" : "MISS"}
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded-full bg-elevated px-2 py-0.5 text-[10px] text-slate-300">
                            <Clock className="h-3 w-3" /> PENDING
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </div>
  );
}
