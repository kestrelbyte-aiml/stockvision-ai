import { useEffect, useState } from "react";
import {
  Activity,
  Cpu,
  FlaskConical,
  Pause,
  Play,
  RotateCcw,
  ShieldAlert,
  Sliders,
  StepForward,
} from "lucide-react";
import { useToast } from "../context/ToastContext";
import {
  fetchMarketReplay,
  optimizePortfolio,
  runBacktest,
  runMarketTwin,
  runMonteCarlo,
  runRiskAnalyzer,
} from "../services/api";
import type { ExchangeCode } from "../types/markets";
import type {
  BacktestResponse,
  MarketTwinResponse,
  MonteCarloResponse,
  PortfolioOptimizationResponse,
  ReplaySessionResponse,
  RiskAnalysisResponse,
} from "../types/quant";

type QuantTab =
  | "RISK"
  | "MONTE_CARLO"
  | "OPTIMIZER"
  | "BACKTEST"
  | "MARKET_TWIN"
  | "REPLAY";

const DEFAULT_HOLDINGS = [
  { symbol: "RELIANCE", exchange: "NSE" as ExchangeCode, value: 350000 },
  { symbol: "TCS", exchange: "NSE" as ExchangeCode, value: 350000 },
  { symbol: "HDFCBANK", exchange: "NSE" as ExchangeCode, value: 300000 },
];

export function QuantLabPage() {
  const { notify } = useToast();
  const [tab, setTab] = useState<QuantTab>("RISK");
  const [busy, setBusy] = useState(false);

  // Shared symbol inputs
  const [symbol, setSymbol] = useState("RELIANCE");
  const [exchange, setExchange] = useState<ExchangeCode>("NSE");

  // Risk & Twin holdings
  const [riskRes, setRiskRes] = useState<RiskAnalysisResponse | null>(null);

  // Monte Carlo
  const [mcCapital, setMcCapital] = useState(100000);
  const [mcDays, setMcDays] = useState(90);
  const [mcRes, setMcRes] = useState<MonteCarloResponse | null>(null);

  // Optimizer
  const [optTickersText, setOptTickersText] = useState(
    "RELIANCE:NSE, TCS:NSE, HDFCBANK:NSE, INFY:NSE"
  );
  const [optRes, setOptRes] = useState<PortfolioOptimizationResponse | null>(null);

  // Backtest
  const [btStrategy, setBtStrategy] = useState("MA_CROSSOVER");
  const [btPeriod, setBtPeriod] = useState("2y");
  const [btRes, setBtRes] = useState<BacktestResponse | null>(null);

  // Market Twin
  const [twinScenario, setTwinScenario] = useState("MARKET_CRASH_15");
  const [twinRes, setTwinRes] = useState<MarketTwinResponse | null>(null);

  // Market Replay
  const [replay, setReplay] = useState<ReplaySessionResponse | null>(null);
  const [cursor, setCursor] = useState(30);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    if (!playing || !replay) return;
    const t = window.setInterval(() => {
      setCursor((c) => {
        if (c >= replay.bars.length - 1) {
          setPlaying(false);
          return c;
        }
        return c + 1;
      });
    }, 350);
    return () => window.clearInterval(t);
  }, [playing, replay]);

  const handleRunRisk = async (useActiveAccount: boolean) => {
    setBusy(true);
    try {
      const res = await runRiskAnalyzer(
        useActiveAccount
          ? { benchmark_symbol: "NIFTY50" }
          : { holdings: DEFAULT_HOLDINGS, benchmark_symbol: "NIFTY50" }
      );
      setRiskRes(res);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Risk analysis failed (ensure holdings exist or use Sample Basket).", "error");
    } finally {
      setBusy(false);
    }
  };

  const handleRunMc = async () => {
    setBusy(true);
    try {
      const res = await runMonteCarlo({
        symbol,
        exchange,
        initial_capital: mcCapital,
        horizon_days: mcDays,
        num_simulations: 500,
      });
      setMcRes(res);
    } catch {
      notify("Monte Carlo simulation failed.", "error");
    } finally {
      setBusy(false);
    }
  };

  const handleOptimize = async () => {
    const assets = optTickersText
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean)
      .map((tok) => {
        const [sym, ex] = tok.split(":");
        return {
          symbol: (sym || "").trim().toUpperCase(),
          exchange: ((ex || "NSE").trim().toUpperCase() as ExchangeCode),
        };
      });
    setBusy(true);
    try {
      const res = await optimizePortfolio({ assets, risk_free_rate_pct: 6.5 });
      setOptRes(res);
    } catch {
      notify("Portfolio optimization failed (provide 2-10 valid SYMBOL:EXCHANGE pairs).", "error");
    } finally {
      setBusy(false);
    }
  };

  const handleBacktest = async () => {
    setBusy(true);
    try {
      const res = await runBacktest({
        symbol,
        exchange,
        strategy: btStrategy,
        period: btPeriod,
        initial_capital: 100000,
        commission_bps: 10,
      });
      setBtRes(res);
      notify(`Backtest complete: ${res.metrics.total_return_pct}% return`, "success");
    } catch {
      notify("Strategy backtest failed.", "error");
    } finally {
      setBusy(false);
    }
  };

  const handleTwin = async (useSample: boolean) => {
    setBusy(true);
    try {
      const res = await runMarketTwin({
        scenario: twinScenario,
        holdings: useSample ? DEFAULT_HOLDINGS : undefined,
      });
      setTwinRes(res);
    } catch {
      notify("AI Market Twin stress simulation failed (try Sample Basket if account has 0 holdings).", "error");
    } finally {
      setBusy(false);
    }
  };

  const handleLoadReplay = async () => {
    setBusy(true);
    try {
      const res = await fetchMarketReplay(exchange, symbol, "6mo");
      setReplay(res);
      setCursor(res.default_cursor);
      setPlaying(false);
    } catch {
      notify("Failed to load Market Replay bars.", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div>
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <Cpu className="h-5 w-5 text-accentCyan" />
          Institutional Quantitative &amp; Strategy Lab
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Portfolio Risk (VaR/CVaR/Sharpe/Sortino), GBM Monte Carlo, Efficient Frontier Optimizer, Strategy Backtesting, AI Market Twin &amp; Zero-Lookahead Replay.
        </p>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-borderSubtle pb-2">
        {(
          [
            { id: "RISK", label: "Risk Analyzer", icon: ShieldAlert },
            { id: "MONTE_CARLO", label: "Monte Carlo", icon: Activity },
            { id: "OPTIMIZER", label: "Portfolio Optimizer", icon: Sliders },
            { id: "BACKTEST", label: "Backtesting Lab", icon: FlaskConical },
            { id: "MARKET_TWIN", label: "AI Market Twin", icon: Cpu },
            { id: "REPLAY", label: "Market Replay Studio", icon: Play },
          ] as const
        ).map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                tab === t.id
                  ? "bg-accentBlue text-white"
                  : "bg-panel text-slate-300 border border-borderSubtle hover:bg-elevated"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* 1. RISK ANALYZER */}
      {tab === "RISK" && (
        <div className="space-y-4">
          <div className="rounded-xl bg-panel border border-borderSubtle p-4 flex flex-wrap gap-3 items-center justify-between">
            <div className="text-xs text-slate-300">
              Evaluate 1Y Volatility, Beta vs NIFTY50, Sharpe, Sortino, Max Drawdown, 95%/99% Historical VaR, Expected Shortfall (CVaR) &amp; Correlation Matrix.
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleRunRisk(true)}
                className="rounded-lg bg-accentBlue px-3 py-1.5 text-xs font-semibold text-white"
              >
                Analyze Active Account
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleRunRisk(false)}
                className="rounded-lg bg-elevated border border-borderSubtle px-3 py-1.5 text-xs text-slate-200"
              >
                Analyze Sample Basket (RELIANCE/TCS/HDFC)
              </button>
            </div>
          </div>

          {riskRes && (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-5 gap-3 font-mono">
                {[
                  { k: "Ann. Return", v: `${riskRes.metrics.annualized_return_pct}%` },
                  { k: "Ann. Volatility", v: `${riskRes.metrics.annualized_volatility_pct}%` },
                  { k: "Sharpe / Sortino", v: `${riskRes.metrics.sharpe_ratio} / ${riskRes.metrics.sortino_ratio}` },
                  { k: "Max Drawdown", v: `${riskRes.metrics.max_drawdown_pct}%` },
                  { k: `Beta vs ${riskRes.benchmark_symbol}`, v: `${riskRes.metrics.beta ?? "N/A"}` },
                  { k: "95% Daily VaR", v: `${riskRes.metrics.var_95_daily_pct}%` },
                  { k: "99% Daily VaR", v: `${riskRes.metrics.var_99_daily_pct}%` },
                  { k: "95% CVaR (ES)", v: `${riskRes.metrics.cvar_95_daily_pct}%` },
                  { k: "VaR Loss Amt", v: `${riskRes.currency} ${riskRes.metrics.var_95_amount.toLocaleString()}` },
                  { k: "Observations", v: `${riskRes.observations} days` },
                ].map((m) => (
                  <div
                    key={m.k}
                    className="rounded-xl bg-panel border border-borderSubtle p-3"
                  >
                    <div className="text-[11px] text-slate-400">{m.k}</div>
                    <div className="text-sm font-bold text-white mt-1">{m.v}</div>
                  </div>
                ))}
              </div>

              <div className="rounded-xl bg-panel border border-borderSubtle p-4 overflow-x-auto">
                <h4 className="text-xs font-semibold text-white mb-2">
                  Asset Correlation Matrix
                </h4>
                <table className="text-xs font-mono">
                  <thead>
                    <tr>
                      <th className="p-2 text-left text-slate-400">Asset</th>
                      {riskRes.correlation_labels.map((lbl) => (
                        <th key={lbl} className="p-2 text-right text-slate-400">
                          {lbl}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {riskRes.correlation_labels.map((lbl, rIdx) => (
                      <tr key={lbl}>
                        <td className="p-2 font-semibold text-white">{lbl}</td>
                        {riskRes.correlation_matrix[rIdx].map((val, cIdx) => (
                          <td
                            key={cIdx}
                            className={`p-2 text-right ${
                              val > 0.7
                                ? "text-accentAmber"
                                : val < 0.2
                                  ? "text-accentEmerald"
                                  : "text-slate-200"
                            }`}
                          >
                            {val.toFixed(2)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      )}

      {/* 2. MONTE CARLO */}
      {tab === "MONTE_CARLO" && (
        <div className="space-y-4">
          <div className="rounded-xl bg-panel border border-borderSubtle p-4 grid grid-cols-2 sm:grid-cols-5 gap-3 items-end">
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Symbol</label>
              <input
                value={symbol}
                onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-1.5 text-xs font-mono text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Exchange</label>
              <select
                value={exchange}
                onChange={(e) => setExchange(e.target.value as ExchangeCode)}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-white"
              >
                <option value="NSE">NSE</option>
                <option value="NASDAQ">NASDAQ</option>
                <option value="NYSE">NYSE</option>
                <option value="INDEX">INDEX</option>
                <option value="CRYPTO">CRYPTO</option>
                <option value="FOREX">FOREX</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Capital</label>
              <input
                type="number"
                value={mcCapital}
                onChange={(e) => setMcCapital(Number(e.target.value))}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-1.5 text-xs font-mono text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Horizon Days</label>
              <input
                type="number"
                value={mcDays}
                min={5}
                max={252}
                onChange={(e) => setMcDays(Number(e.target.value))}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-1.5 text-xs font-mono text-white"
              />
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleRunMc()}
              className="rounded-lg bg-accentBlue px-3 py-2 text-xs font-semibold text-white"
            >
              {busy ? "Simulating..." : "Run 500 GBM Paths"}
            </button>
          </div>

          {mcRes && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 font-mono">
                {[
                  { k: "5th Pct (Worst Case)", v: `${mcRes.currency} ${mcRes.summary.p5_worst_case.toLocaleString()}` },
                  { k: "Median Terminal", v: `${mcRes.currency} ${mcRes.summary.median_terminal.toLocaleString()}` },
                  { k: "95th Pct (Best Case)", v: `${mcRes.currency} ${mcRes.summary.p95_best_case.toLocaleString()}` },
                  { k: "Prob. of Profit", v: `${mcRes.summary.probability_of_profit_pct}%` },
                  { k: "10%+ Drawdown Risk", v: `${mcRes.summary.probability_10pct_drawdown_pct}%` },
                ].map((c) => (
                  <div
                    key={c.k}
                    className="rounded-xl bg-panel border border-borderSubtle p-3"
                  >
                    <div className="text-[11px] text-slate-400">{c.k}</div>
                    <div className="text-sm font-bold text-white mt-1">{c.v}</div>
                  </div>
                ))}
              </div>
              <div className="rounded-xl bg-panel border border-borderSubtle p-4">
                <h4 className="text-xs font-semibold text-white mb-3">
                  Terminal Wealth Distribution ({mcRes.num_simulations} simulated paths • Hist Ann Vol {mcRes.empirical_annual_vol_pct}%)
                </h4>
                <div className="grid grid-cols-4 sm:grid-cols-6 gap-2 items-end h-36">
                  {mcRes.terminal_distribution.map((b, i) => {
                    const maxC = Math.max(
                      ...mcRes.terminal_distribution.map((x) => x.count),
                      1
                    );
                    const pct = Math.max(8, (b.count / maxC) * 100);
                    return (
                      <div key={i} className="flex flex-col items-center h-full justify-end">
                        <span className="text-[10px] font-mono text-slate-400">
                          {b.count}
                        </span>
                        <div
                          className="w-full rounded-t bg-accentCyan/70"
                          style={{ height: `${pct}%` }}
                        />
                        <span className="text-[9px] font-mono text-slate-500 truncate w-full text-center mt-1">
                          {b.bucket.split("-")[0]}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 3. OPTIMIZER */}
      {tab === "OPTIMIZER" && (
        <div className="space-y-4">
          <div className="rounded-xl bg-panel border border-borderSubtle p-4 flex flex-col sm:flex-row gap-3 items-stretch sm:items-end">
            <div className="flex-1">
              <label className="block text-[11px] text-slate-400 mb-1">
                Asset Universe (comma-separated SYMBOL:EXCHANGE)
              </label>
              <input
                value={optTickersText}
                onChange={(e) => setOptTickersText(e.target.value)}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs font-mono text-white"
              />
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleOptimize()}
              className="rounded-lg bg-accentBlue px-4 py-2 text-xs font-semibold text-white"
            >
              {busy ? "Optimizing..." : "Optimize Allocation"}
            </button>
          </div>

          {optRes && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              {optRes.portfolios.map((p) => (
                <div
                  key={p.strategy}
                  className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3"
                >
                  <div className="flex justify-between items-center">
                    <span className="text-xs font-bold text-accentCyan">
                      {p.strategy}
                    </span>
                    <span className="font-mono text-xs text-white">
                      Sharpe {p.sharpe_ratio}
                    </span>
                  </div>
                  <div className="text-[11px] font-mono text-slate-400">
                    Ret: <span className="text-accentEmerald">{p.expected_return_pct}%</span> • Vol: {p.annual_volatility_pct}%
                  </div>
                  <div className="space-y-1.5">
                    {p.allocations.map((a) => (
                      <div key={a.asset} className="text-xs font-mono">
                        <div className="flex justify-between">
                          <span className="text-slate-200">{a.asset}</span>
                          <span className="text-white">{a.weight_pct}%</span>
                        </div>
                        <div className="h-1.5 rounded bg-canvas overflow-hidden">
                          <div
                            className="h-full bg-accentBlue"
                            style={{ width: `${a.weight_pct}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* 4. BACKTEST */}
      {tab === "BACKTEST" && (
        <div className="space-y-4">
          <div className="rounded-xl bg-panel border border-borderSubtle p-4 grid grid-cols-2 sm:grid-cols-5 gap-3 items-end">
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Symbol</label>
              <input
                value={symbol}
                onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-1.5 text-xs font-mono text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Exchange</label>
              <select
                value={exchange}
                onChange={(e) => setExchange(e.target.value as ExchangeCode)}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-white"
              >
                <option value="NSE">NSE</option>
                <option value="NASDAQ">NASDAQ</option>
                <option value="NYSE">NYSE</option>
                <option value="CRYPTO">CRYPTO</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Strategy</label>
              <select
                value={btStrategy}
                onChange={(e) => setBtStrategy(e.target.value)}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-white"
              >
                <option value="MA_CROSSOVER">MA Crossover (20/50)</option>
                <option value="RSI_MEAN_REVERSION">RSI Mean Reversion</option>
                <option value="MACD_SIGNAL">MACD Signal Cross</option>
                <option value="BOLLINGER_BREAKOUT">Bollinger Reversion</option>
                <option value="BUY_AND_HOLD">Buy &amp; Hold</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Window</label>
              <select
                value={btPeriod}
                onChange={(e) => setBtPeriod(e.target.value)}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-white"
              >
                <option value="1y">1 Year</option>
                <option value="2y">2 Years</option>
                <option value="5y">5 Years</option>
              </select>
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleBacktest()}
              className="rounded-lg bg-accentBlue px-3 py-2 text-xs font-semibold text-white"
            >
              {busy ? "Backtesting..." : "Run Backtest"}
            </button>
          </div>

          {btRes && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 font-mono">
                {[
                  { k: "Strategy Return", v: `${btRes.metrics.total_return_pct}%` },
                  { k: "Buy & Hold", v: `${btRes.metrics.buy_and_hold_return_pct}%` },
                  { k: "CAGR / Sharpe", v: `${btRes.metrics.cagr_pct}% / ${btRes.metrics.sharpe_ratio}` },
                  { k: "Max Drawdown", v: `${btRes.metrics.max_drawdown_pct}%` },
                  { k: "Trades / Win %", v: `${btRes.metrics.trade_count} / ${btRes.metrics.win_rate_pct}%` },
                ].map((m) => (
                  <div
                    key={m.k}
                    className="rounded-xl bg-panel border border-borderSubtle p-3"
                  >
                    <div className="text-[11px] text-slate-400">{m.k}</div>
                    <div className="text-sm font-bold text-white mt-1">{m.v}</div>
                  </div>
                ))}
              </div>
              {btRes.trades.length > 0 && (
                <div className="rounded-xl bg-panel border border-borderSubtle p-4 overflow-x-auto">
                  <h4 className="text-xs font-semibold text-white mb-2">
                    Causal Trade Ledger (Last {btRes.trades.length} Trades, 10 bps slippage/fee)
                  </h4>
                  <table className="w-full text-xs font-mono">
                    <thead>
                      <tr className="text-left text-slate-400 border-b border-borderSubtle">
                        <th className="py-1.5">Entry</th>
                        <th className="py-1.5">Exit</th>
                        <th className="py-1.5 text-right">Entry Px</th>
                        <th className="py-1.5 text-right">Exit Px</th>
                        <th className="py-1.5 text-right">Return %</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-borderSubtle/40">
                      {btRes.trades.slice(-12).map((tr, i) => (
                        <tr key={i}>
                          <td className="py-1.5">{tr.entry_date}</td>
                          <td className="py-1.5">{tr.exit_date}</td>
                          <td className="py-1.5 text-right">{tr.entry_price}</td>
                          <td className="py-1.5 text-right">{tr.exit_price}</td>
                          <td
                            className={`py-1.5 text-right font-semibold ${
                              tr.return_pct >= 0 ? "text-accentEmerald" : "text-accentRose"
                            }`}
                          >
                            {tr.return_pct >= 0 ? "+" : ""}
                            {tr.return_pct}%
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* 5. AI MARKET TWIN */}
      {tab === "MARKET_TWIN" && (
        <div className="space-y-4">
          <div className="rounded-xl bg-panel border border-borderSubtle p-4 flex flex-wrap gap-3 items-center justify-between">
            <select
              value={twinScenario}
              onChange={(e) => setTwinScenario(e.target.value)}
              className="rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white"
            >
              <option value="MARKET_CRASH_15">Global Equity Crash (-15% Index Shock)</option>
              <option value="VOLATILITY_SPIKE">Volatility Regime Spike</option>
              <option value="RATE_HIKE_100BPS">Central Bank +100 bps Rate Hike</option>
              <option value="INR_DEPRECIATION_5">INR Depreciation (+5% USD/INR)</option>
              <option value="TECH_PULLBACK_12">Growth / Tech Valuation Pullback (-12%)</option>
            </select>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleTwin(false)}
                className="rounded-lg bg-accentBlue px-3 py-2 text-xs font-semibold text-white"
              >
                Stress Test Active Account
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleTwin(true)}
                className="rounded-lg bg-elevated border border-borderSubtle px-3 py-2 text-xs text-white"
              >
                Stress Test Sample Basket
              </button>
            </div>
          </div>

          {twinRes && (
            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
              <div className="flex flex-wrap justify-between gap-2 text-xs">
                <span className="text-slate-300">{twinRes.description}</span>
                <span
                  className={`font-mono font-bold ${
                    twinRes.projected_impact_pct >= 0
                      ? "text-accentEmerald"
                      : "text-accentRose"
                  }`}
                >
                  Portfolio Impact: {twinRes.projected_impact_pct >= 0 ? "+" : ""}
                  {twinRes.projected_impact_pct}% ({twinRes.currency}{" "}
                  {twinRes.projected_pnl.toLocaleString()})
                </span>
              </div>
              <table className="w-full text-xs font-mono">
                <thead>
                  <tr className="text-left text-slate-400 border-b border-borderSubtle">
                    <th className="py-1.5">Asset</th>
                    <th className="py-1.5 text-right">1Y Beta</th>
                    <th className="py-1.5 text-right">Before</th>
                    <th className="py-1.5 text-right">After</th>
                    <th className="py-1.5 text-right">Impact</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-borderSubtle/40">
                  {twinRes.holdings.map((h) => (
                    <tr key={h.symbol}>
                      <td className="py-2 text-white">
                        {h.symbol}.{h.exchange}
                      </td>
                      <td className="py-2 text-right">{h.empirical_beta}</td>
                      <td className="py-2 text-right">{h.value_before.toLocaleString()}</td>
                      <td className="py-2 text-right">{h.value_after.toLocaleString()}</td>
                      <td
                        className={`py-2 text-right font-semibold ${
                          h.projected_impact_pct >= 0
                            ? "text-accentEmerald"
                            : "text-accentRose"
                        }`}
                      >
                        {h.projected_impact_pct}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* 6. MARKET REPLAY STUDIO */}
      {tab === "REPLAY" && (
        <div className="space-y-4">
          <div className="rounded-xl bg-panel border border-borderSubtle p-4 flex flex-wrap gap-3 items-center justify-between">
            <div className="flex gap-2">
              <input
                value={symbol}
                onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                className="w-32 rounded-lg bg-canvas border border-borderSubtle px-3 py-1.5 text-xs font-mono text-white"
              />
              <select
                value={exchange}
                onChange={(e) => setExchange(e.target.value as ExchangeCode)}
                className="rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-white"
              >
                <option value="NSE">NSE</option>
                <option value="NASDAQ">NASDAQ</option>
                <option value="CRYPTO">CRYPTO</option>
              </select>
              <button
                type="button"
                onClick={() => void handleLoadReplay()}
                className="rounded-lg bg-accentBlue px-3 py-1.5 text-xs font-semibold text-white"
              >
                Load Causal Session
              </button>
            </div>

            {replay && (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setPlaying((p) => !p)}
                  className="inline-flex items-center gap-1 rounded-lg bg-elevated border border-borderSubtle px-3 py-1.5 text-xs text-white"
                >
                  {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                  {playing ? "Pause" : "Play"}
                </button>
                <button
                  type="button"
                  onClick={() =>
                    setCursor((c) => Math.min(replay.bars.length - 1, c + 1))
                  }
                  className="inline-flex items-center gap-1 rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-slate-200"
                >
                  <StepForward className="h-3.5 w-3.5" /> Step +1
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setPlaying(false);
                    setCursor(replay.default_cursor);
                  }}
                  className="inline-flex items-center gap-1 rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-slate-200"
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Reset
                </button>
              </div>
            )}
          </div>

          {replay && (
            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
              <div className="flex flex-wrap justify-between text-xs font-mono">
                <span className="text-accentCyan">
                  Bar {cursor + 1} / {replay.total_bars} — Date:{" "}
                  {replay.bars[cursor]?.date}
                </span>
                <span className="text-slate-300">
                  Close: {replay.currency} {replay.bars[cursor]?.close} | SMA20:{" "}
                  {replay.bars[cursor]?.sma20 ?? "—"} | RSI14:{" "}
                  {replay.bars[cursor]?.rsi14 ?? "—"}
                </span>
              </div>
              <input
                type="range"
                min={1}
                max={replay.bars.length - 1}
                value={cursor}
                onChange={(e) => {
                  setPlaying(false);
                  setCursor(Number(e.target.value));
                }}
                className="w-full"
              />
              <div className="text-[11px] text-slate-400">
                {replay.lookahead_guarantee}
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs font-mono">
                  <thead>
                    <tr className="text-left text-slate-400 border-b border-borderSubtle">
                      <th className="py-1">Date</th>
                      <th className="py-1 text-right">Open</th>
                      <th className="py-1 text-right">High</th>
                      <th className="py-1 text-right">Low</th>
                      <th className="py-1 text-right">Close</th>
                      <th className="py-1 text-right">Causal RSI14</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-borderSubtle/40">
                    {replay.bars
                      .slice(Math.max(0, cursor - 9), cursor + 1)
                      .reverse()
                      .map((b) => (
                        <tr key={b.time}>
                          <td className="py-1">{b.date}</td>
                          <td className="py-1 text-right">{b.open}</td>
                          <td className="py-1 text-right">{b.high}</td>
                          <td className="py-1 text-right">{b.low}</td>
                          <td className="py-1 text-right text-white font-semibold">
                            {b.close}
                          </td>
                          <td className="py-1 text-right text-accentCyan">
                            {b.rsi14 ?? "—"}
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
