import { useEffect, useRef, useState } from "react";
import { AUTH_TOKEN_STORAGE_KEY, fetchMarketQuote } from "../services/api";
import type { ExchangeCode, MarketQuote } from "../types/markets";

export type StreamStatus = "CONNECTING" | "CONNECTED" | "RECONNECTING" | "UNAVAILABLE";

function resolveWsUrl(token: string): string {
  const configured = import.meta.env.VITE_WS_BASE_URL;
  if (configured) {
    return `${configured.replace(/\/$/, "")}/quotes?token=${encodeURIComponent(token)}`;
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/ws/quotes?token=${encodeURIComponent(token)}`;
}

export function useQuoteStream(symbol: string, exchange: ExchangeCode) {
  const [liveQuote, setLiveQuote] = useState<MarketQuote | null>(null);
  const [streamStatus, setStreamStatus] = useState<StreamStatus>("CONNECTING");
  const [feedNotice, setFeedNotice] = useState<string | null>(null);
  const [lastTickAt, setLastTickAt] = useState<number | null>(null);
  const [tickCount, setTickCount] = useState<number>(0);
  const wsRef = useRef<WebSocket | null>(null);
  const lastWsFrameRef = useRef<number>(0);
  const lastSignatureRef = useRef<string>("");

  useEffect(() => {
    setTickCount(0);
    lastSignatureRef.current = "";
    const token = localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
    if (!token || !symbol) {
      return;
    }

    let cancelled = false;
    let reconnectTimer: number | undefined;
    let heartbeatTimer: number | undefined;
    let restFallbackTimer: number | undefined;

    const applyIncomingQuote = (q: MarketQuote) => {
      const sig = `${q.symbol}|${q.exchange}|${q.last_price}|${q.as_of_utc}`;
      if (sig === lastSignatureRef.current) {
        return; // Avoid redundant React renders when market is closed/unchanged
      }
      lastSignatureRef.current = sig;
      setLiveQuote(q);
      setLastTickAt(Date.now());
      setTickCount((c) => c + 1);
    };

    const connect = () => {
      if (cancelled) return;
      setStreamStatus("CONNECTING");
      const ws = new WebSocket(resolveWsUrl(token));
      wsRef.current = ws;

      ws.onopen = () => {
        if (cancelled) return;
        setStreamStatus("CONNECTED");
        setFeedNotice(null);
        lastWsFrameRef.current = Date.now();
        ws.send(JSON.stringify({ action: "subscribe", symbol, exchange }));

        if (heartbeatTimer !== undefined) window.clearInterval(heartbeatTimer);
        heartbeatTimer = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ action: "ping" }));
          }
        }, 18000);
      };

      ws.onmessage = (event) => {
        if (cancelled) return;
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === "quote" && msg.data) {
            lastWsFrameRef.current = Date.now();
            applyIncomingQuote(msg.data as MarketQuote);
            setFeedNotice(null);
          } else if (msg.type === "feed_unavailable") {
            setFeedNotice(msg.detail || "Market quote feed unavailable.");
          }
        } catch {
          // Ignore malformed frames
        }
      };

      ws.onclose = () => {
        if (cancelled) return;
        setStreamStatus("RECONNECTING");
        reconnectTimer = window.setTimeout(connect, 3000);
      };

      ws.onerror = () => {
        setStreamStatus("UNAVAILABLE");
      };
    };

    connect();

    // Clean REST live fallback if WS is stalled > 4.5s (e.g., proxy or cold wake)
    restFallbackTimer = window.setInterval(() => {
      if (cancelled) return;
      if (Date.now() - lastWsFrameRef.current > 4500) {
        fetchMarketQuote(symbol, exchange)
          .then((q) => {
            if (!cancelled) applyIncomingQuote(q);
          })
          .catch(() => {
            // Preserve last verified quote
          });
      }
    }, 2500);

    return () => {
      cancelled = true;
      if (reconnectTimer !== undefined) window.clearTimeout(reconnectTimer);
      if (heartbeatTimer !== undefined) window.clearInterval(heartbeatTimer);
      if (restFallbackTimer !== undefined) window.clearInterval(restFallbackTimer);
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.close();
      }
    };
  }, [symbol, exchange]);

  return { liveQuote, streamStatus, feedNotice, lastTickAt, tickCount };
}
