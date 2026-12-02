import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Download, PieChart, Plus, Trash2 } from "lucide-react";
import { useToast } from "../context/ToastContext";
import {
  addPortfolioHolding,
  createPortfolio,
  deletePortfolio,
  deletePortfolioHolding,
  downloadPortfolioCsv,
  fetchPortfolios,
} from "../services/api";
import type { ExchangeCode } from "../types/markets";
import type { PortfolioGroupItem } from "../types/quant";
import { formatMoney } from "../utils/format";

export function PortfoliosPage() {
  const { notify } = useToast();
  const [portfolios, setPortfolios] = useState<PortfolioGroupItem[]>([]);
  const [loading, setLoading] = useState(true);

  const [newName, setNewName] = useState("");
  const [newBench, setNewBench] = useState("NIFTY50");
  const [newCurr, setNewCurr] = useState("INR");

  const [selectedId, setSelectedId] = useState<string>("");
  const [hSym, setHSym] = useState("RELIANCE");
  const [hEx, setHEx] = useState<ExchangeCode>("NSE");
  const [hQty, setHQty] = useState(10);
  const [hPrice, setHPrice] = useState(1250);

  const loadPortfolios = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchPortfolios();
      setPortfolios(data);
      if (data.length > 0 && !selectedId) {
        setSelectedId(data[0].id);
      }
    } catch {
      notify("Failed to load portfolios.", "error");
    } finally {
      setLoading(false);
    }
  }, [selectedId, notify]);

  useEffect(() => {
    void loadPortfolios();
  }, [loadPortfolios]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    try {
      const created = await createPortfolio({
        name: newName,
        benchmark_symbol: newBench,
        currency: newCurr,
      });
      setNewName("");
      setSelectedId(created.id);
      notify("Portfolio created.", "success");
      await loadPortfolios();
    } catch {
      notify("Could not create portfolio.", "error");
    }
  };

  const handleAddHolding = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedId) return;
    try {
      await addPortfolioHolding(selectedId, {
        symbol: hSym,
        exchange: hEx,
        quantity: hQty,
        avg_price: hPrice,
      });
      notify(`Saved ${hSym} holding.`, "success");
      await loadPortfolios();
    } catch {
      notify("Failed to save holding.", "error");
    }
  };

  const active = portfolios.find((p) => p.id === selectedId) ?? portfolios[0] ?? null;

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div>
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <PieChart className="h-5 w-5 text-accentCyan" />
          Multi-Portfolio Manager &amp; Benchmark Analytics
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Create separate research/investment portfolios, monitor live mark-to-market P&amp;L, sector diversification, and benchmark performance.
        </p>
      </div>

      {/* Create Portfolio */}
      <form
        onSubmit={handleCreate}
        className="rounded-xl bg-panel border border-borderSubtle p-4 flex flex-wrap gap-3 items-end"
      >
        <div className="flex-1 min-w-[180px]">
          <label className="block text-[11px] text-slate-400 mb-1">Portfolio Name</label>
          <input
            required
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="e.g. Long-Term India Compounders"
            className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-1.5 text-xs text-white"
          />
        </div>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Benchmark</label>
          <select
            value={newBench}
            onChange={(e) => setNewBench(e.target.value)}
            className="rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-white"
          >
            <option value="NIFTY50">NIFTY 50</option>
            <option value="SENSEX">SENSEX</option>
            <option value="SP500">S&amp;P 500</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Currency</label>
          <select
            value={newCurr}
            onChange={(e) => setNewCurr(e.target.value)}
            className="rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs text-white"
          >
            <option value="INR">INR</option>
            <option value="USD">USD</option>
          </select>
        </div>
        <button
          type="submit"
          className="inline-flex items-center gap-1 rounded-lg bg-accentBlue px-3.5 py-1.5 text-xs font-semibold text-white"
        >
          <Plus className="h-3.5 w-3.5" /> Create Portfolio
        </button>
      </form>

      {/* Portfolio Tabs */}
      {portfolios.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {portfolios.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => setSelectedId(p.id)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium border ${
                active?.id === p.id
                  ? "bg-accentBlue text-white border-accentBlue"
                  : "bg-panel text-slate-300 border-borderSubtle"
              }`}
            >
              {p.name} ({p.holdings.length})
            </button>
          ))}
        </div>
      )}

      {!loading && !active && (
        <div className="rounded-xl bg-panel border border-borderSubtle p-6 text-xs text-slate-400 text-center">
          No custom portfolios created yet. Create one above to track sector allocation and benchmark P&amp;L.
        </div>
      )}

      {active && (
        <div className="space-y-4">
          {/* Summary Strip */}
          <div className="rounded-xl bg-panel border border-borderSubtle p-4 flex flex-wrap items-center justify-between gap-4">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs font-mono flex-1">
              <div>
                <div className="text-slate-400">Invested</div>
                <div className="text-sm font-bold text-white">
                  {formatMoney(active.total_invested, active.currency)}
                </div>
              </div>
              <div>
                <div className="text-slate-400">Live Valuation</div>
                <div className="text-sm font-bold text-white">
                  {formatMoney(active.total_value, active.currency)}
                </div>
              </div>
              <div>
                <div className="text-slate-400">Unrealized P&amp;L</div>
                <div
                  className={`text-sm font-bold ${
                    active.total_pnl >= 0 ? "text-accentEmerald" : "text-accentRose"
                  }`}
                >
                  {formatMoney(active.total_pnl, active.currency)} ({active.total_pnl_pct}%)
                </div>
              </div>
              <div>
                <div className="text-slate-400">Benchmark ({active.benchmark_symbol})</div>
                <div className="text-sm font-bold text-accentCyan">
                  {active.benchmark_quote
                    ? `${active.benchmark_quote.last_price.toLocaleString()} (${active.benchmark_quote.change_percent >= 0 ? "+" : ""}${active.benchmark_quote.change_percent}%)`
                    : "Unavailable"}
                </div>
              </div>
            </div>

            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => void downloadPortfolioCsv(active.id, active.name)}
                className="inline-flex items-center gap-1 rounded-lg bg-canvas border border-borderSubtle px-3 py-1.5 text-xs text-slate-200"
              >
                <Download className="h-3.5 w-3.5" /> CSV
              </button>
              <button
                type="button"
                onClick={() =>
                  deletePortfolio(active.id).then(() => {
                    setSelectedId("");
                    void loadPortfolios();
                  })
                }
                className="inline-flex items-center gap-1 rounded-lg bg-accentRose/15 border border-accentRose/30 px-2.5 py-1.5 text-xs text-rose-300"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          {/* Add Holding */}
          <form
            onSubmit={handleAddHolding}
            className="rounded-xl bg-panel border border-borderSubtle p-4 grid grid-cols-2 sm:grid-cols-5 gap-3 items-end"
          >
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Symbol</label>
              <input
                value={hSym}
                onChange={(e) => setHSym(e.target.value.toUpperCase())}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs font-mono text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Exchange</label>
              <select
                value={hEx}
                onChange={(e) => setHEx(e.target.value as ExchangeCode)}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-2 py-1.5 text-xs text-white"
              >
                <option value="NSE">NSE</option>
                <option value="BSE">BSE</option>
                <option value="NASDAQ">NASDAQ</option>
                <option value="NYSE">NYSE</option>
                <option value="CRYPTO">CRYPTO</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Quantity</label>
              <input
                type="number"
                step="0.01"
                value={hQty}
                onChange={(e) => setHQty(Number(e.target.value))}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs font-mono text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Avg Buy Price</label>
              <input
                type="number"
                step="0.01"
                value={hPrice}
                onChange={(e) => setHPrice(Number(e.target.value))}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-2.5 py-1.5 text-xs font-mono text-white"
              />
            </div>
            <button
              type="submit"
              className="rounded-lg bg-accentEmerald hover:bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white"
            >
              Add / Update Holding
            </button>
          </form>

          {/* Holdings + Sector Allocation */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="lg:col-span-2 rounded-xl bg-panel border border-borderSubtle p-4 overflow-x-auto">
              <table className="w-full text-xs font-mono">
                <thead>
                  <tr className="text-left text-slate-400 border-b border-borderSubtle">
                    <th className="py-2">Asset</th>
                    <th className="py-2 text-right">Qty</th>
                    <th className="py-2 text-right">Avg</th>
                    <th className="py-2 text-right">LTP</th>
                    <th className="py-2 text-right">Value</th>
                    <th className="py-2 text-right">P&amp;L</th>
                    <th className="py-2" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-borderSubtle/40">
                  {active.holdings.map((h) => (
                    <tr key={h.id}>
                      <td className="py-2 text-white">
                        {h.symbol}.{h.exchange}
                      </td>
                      <td className="py-2 text-right">{h.quantity}</td>
                      <td className="py-2 text-right">{h.avg_price}</td>
                      <td className="py-2 text-right">{h.last_price}</td>
                      <td className="py-2 text-right">{h.current_value.toLocaleString()}</td>
                      <td
                        className={`py-2 text-right font-semibold ${
                          h.unrealized_pnl >= 0 ? "text-accentEmerald" : "text-accentRose"
                        }`}
                      >
                        {h.unrealized_pnl_pct}%
                      </td>
                      <td className="py-2 text-right">
                        <button
                          type="button"
                          onClick={() =>
                            deletePortfolioHolding(active.id, h.id).then(() =>
                              loadPortfolios()
                            )
                          }
                          className="text-slate-400 hover:text-rose-400"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
              <h4 className="text-xs font-semibold text-white">Sector Allocation</h4>
              {active.sector_allocation.map((s) => (
                <div key={s.sector} className="space-y-1 text-xs">
                  <div className="flex justify-between">
                    <span className="text-slate-300">{s.sector}</span>
                    <span className="font-mono text-white">{s.weight_pct}%</span>
                  </div>
                  <div className="h-2 rounded bg-canvas overflow-hidden">
                    <div
                      className="h-full bg-accentCyan"
                      style={{ width: `${s.weight_pct}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
