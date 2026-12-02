import { useState, type FormEvent } from "react";
import { Bot, Send, Sparkles } from "lucide-react";
import { queryResearchAssistant } from "../services/api";
import type { AssistantQueryResponse } from "../types/quant";

interface ChatTurn {
  question: string;
  response: AssistantQueryResponse;
}

const SUGGESTIONS = [
  "Analyze RELIANCE price, Stock DNA, and stored AI forecasts",
  "Summarize AAPL news sentiment and volatility risk",
  "Check NVDA outlook and my portfolio status",
  "What is NIFTY50 market status and momentum?",
];

export function AssistantPage() {
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [loading, setLoading] = useState(false);

  const ask = async (q: string) => {
    const clean = q.trim();
    if (!clean) return;
    setLoading(true);
    try {
      const res = await queryResearchAssistant({ question: clean });
      setTurns((prev) => [...prev, { question: clean, response: res }]);
      setQuestion("");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void ask(question);
  };

  return (
    <div className="max-w-5xl mx-auto space-y-5">
      <div>
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <Bot className="h-5 w-5 text-accentCyan" />
          Grounded AI Quantitative Research Assistant
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Synthesizes verified platform quotes, Stock DNA risk profiles, stored ML/ARIMA runs, news sentiment &amp; your account positions with explicit timestamps.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            type="button"
            disabled={loading}
            onClick={() => void ask(s)}
            className="rounded-lg bg-panel hover:bg-elevated border border-borderSubtle px-3 py-1.5 text-xs text-slate-300"
          >
            <Sparkles className="h-3 w-3 inline mr-1 text-accentCyan" />
            {s}
          </button>
        ))}
      </div>

      <div className="space-y-4">
        {turns.map((t, idx) => (
          <div key={idx} className="space-y-2">
            <div className="rounded-xl bg-accentBlue/15 border border-accentBlue/30 px-4 py-2.5 text-xs text-white font-medium">
              {t.question}
            </div>
            <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3 text-xs text-slate-200 leading-relaxed whitespace-pre-line">
              {t.response.answer_markdown}
              {t.response.citations.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-2 border-t border-borderSubtle">
                  {t.response.citations.map((c, ci) => (
                    <span
                      key={ci}
                      className="rounded bg-canvas border border-borderSubtle px-2 py-0.5 text-[10px] font-mono text-accentCyan"
                    >
                      [{c.type}] {c.label}: {c.detail}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="flex gap-2">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about any stock (RELIANCE, TCS, AAPL, NVDA, NIFTY50, BTCUSD) or your portfolio..."
          className="flex-1 rounded-xl bg-panel border border-borderSubtle px-4 py-2.5 text-xs text-white focus:outline-none focus:border-accentBlue"
        />
        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-xl bg-accentBlue px-4 py-2.5 text-xs font-semibold text-white"
        >
          <Send className="h-3.5 w-3.5" />
          {loading ? "Analyzing..." : "Ask"}
        </button>
      </form>
    </div>
  );
}
