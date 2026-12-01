import { useEffect, useRef, useState } from "react";
import { AUTH_TOKEN_STORAGE_KEY } from "../services/api";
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
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    const token = localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
    if (!token || !symbol) {
      return;
    }

    let cancelled = false;
    let reconnectTimer: number | undefined;

    const connect = () => {
      if (cancelled) return;
      setStreamStatus("CONNECTING");
      const ws = new WebSocket(resolveWsUrl(token));
      wsRef.current = ws;

      ws.onopen = () => {
        if (cancelled) return;
        setStreamStatus("CONNECTED");
        setFeedNotice(null);
        ws.send(JSON.stringify({ action: "subscribe", symbol, exchange }));
      };

      ws.onmessage = (event) => {
        if (cancelled) return;
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === "quote" && msg.data) {
            setLiveQuote(msg.data as MarketQuote);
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
        reconnectTimer = window.setTimeout(connect, 5000);
      };

      ws.onerror = () => {
        setStreamStatus("UNAVAILABLE");
      };
    };

    connect();

    return () => {
      cancelled = true;
      if (reconnectTimer !== undefined) {
        window.clearTimeout(reconnectTimer);
      }
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.close();
      }
    };
  }, [symbol, exchange]);

  return { liveQuote, streamStatus, feedNotice };
}
