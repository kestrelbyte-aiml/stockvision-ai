import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Radio } from "lucide-react";
import { fetchTickerTape } from "../../services/api";
import type { MarketQuote } from "../../types/markets";
import { formatMoney } from "../../utils/format";

export function LiveTickerTape() {
  const navigate = useNavigate();
  const [quotes, setQuotes] = useState<MarketQuote[]>([]);

  useEffect(() => {
    let mounted = true;
    const load = () => {
      fetchTickerTape()
        .then((res) => {
          if (mounted && res.length > 0) setQuotes(res);
        })
        .catch(() => {});
    };

    load();
    const timer = window.setInterval(load, 30000);
    return () => {
      mounted = false;
      window.clearInterval(timer);
    };
  }, []);

  if (quotes.length === 0) return null;

  return (
    <div className="bg-canvas/90 border-b border-borderSubtle px-4 py-1.5 flex items-center gap-3 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden text-[11px] font-mono">
      <span className="shrink-0 inline-flex items-center gap-1 text-accentEmerald font-semibold">
        <Radio className="h-3 w-3 animate-pulse" />
        LIVE TAPE
      </span>
      <div className="flex items-center gap-2.5">
        {quotes.map((q) => {
          const isPos = q.change >= 0;
          return (
            <button
              key={`${q.exchange}-${q.symbol}`}
              type="button"
              onClick={() =>
                navigate(
                  `/markets?symbol=${encodeURIComponent(q.symbol)}&exchange=${q.exchange}`
                )
              }
              className="shrink-0 inline-flex items-center gap-1.5 rounded bg-panel hover:bg-elevated border border-borderSubtle px-2 py-0.5 transition"
            >
              <span className="text-slate-200 font-semibold">
                {q.symbol}
                <span className="text-slate-500">.{q.exchange}</span>
              </span>
              <span className="text-white tabular-nums">
                {formatMoney(q.last_price, q.currency)}
              </span>
              <span
                className={
                  isPos ? "text-accentEmerald" : "text-accentRose"
                }
              >
                {isPos ? "+" : ""}
                {q.change_percent.toFixed(2)}%
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
