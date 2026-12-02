import { useEffect, useRef } from "react";
import {
  ColorType,
  CrosshairMode,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import type { CandleBar, IndicatorBundle, MarketQuote } from "../../types/markets";

export interface ActiveIndicators {
  sma20: boolean;
  sma50: boolean;
  ema12: boolean;
  bollinger: boolean;
  vwap: boolean;
  rsi14: boolean;
  macd: boolean;
}

interface CandlestickChartProps {
  candles: CandleBar[];
  indicators: IndicatorBundle;
  activeIndicators: ActiveIndicators;
  liveQuote?: MarketQuote | null;
}

function toLinePoints(
  points: { time: number; value: number | null }[]
): { time: UTCTimestamp; value: number }[] {
  return points
    .filter((p): p is { time: number; value: number } => p.value !== null)
    .map((p) => ({ time: p.time as UTCTimestamp, value: p.value }));
}

export function CandlestickChart({
  candles,
  indicators,
  activeIndicators,
  liveQuote,
}: CandlestickChartProps) {
  const mainContainerRef = useRef<HTMLDivElement | null>(null);
  const rsiContainerRef = useRef<HTMLDivElement | null>(null);
  const macdContainerRef = useRef<HTMLDivElement | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const lastCandleRef = useRef<CandleBar | null>(null);

  useEffect(() => {
    const container = mainContainerRef.current;
    if (!container || candles.length === 0) return;

    const chart: IChartApi = createChart(container, {
      layout: {
        background: { type: ColorType.Solid, color: "#0E1525" },
        textColor: "#94A3B8",
      },
      grid: {
        vertLines: { color: "#1E293B" },
        horzLines: { color: "#1E293B" },
      },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderColor: "#1E293B" },
      timeScale: {
        borderColor: "#1E293B",
        timeVisible: true,
        secondsVisible: false,
      },
      width: container.clientWidth,
      height: 410,
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#10B981",
      downColor: "#F43F5E",
      borderVisible: false,
      wickUpColor: "#10B981",
      wickDownColor: "#F43F5E",
    });

    candleSeries.setData(
      candles.map((c) => ({
        time: c.time as UTCTimestamp,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      }))
    );
    candleSeriesRef.current = candleSeries;
    lastCandleRef.current = candles[candles.length - 1] ?? null;

    const volumeSeries = chart.addHistogramSeries({
      priceFormat: { type: "volume" },
      priceScaleId: "",
    });
    volumeSeries.priceScale().applyOptions({
      scaleMargins: { top: 0.82, bottom: 0 },
    });
    volumeSeries.setData(
      candles.map((c) => ({
        time: c.time as UTCTimestamp,
        value: c.volume,
        color:
          c.close >= c.open
            ? "rgba(16, 185, 129, 0.28)"
            : "rgba(244, 63, 94, 0.28)",
      }))
    );

    if (activeIndicators.sma20 && indicators.sma20.length > 0) {
      const s = chart.addLineSeries({
        color: "#38BDF8",
        lineWidth: 2,
        title: "SMA 20",
      });
      s.setData(toLinePoints(indicators.sma20));
    }

    if (activeIndicators.sma50 && indicators.sma50.length > 0) {
      const s = chart.addLineSeries({
        color: "#F59E0B",
        lineWidth: 2,
        title: "SMA 50",
      });
      s.setData(toLinePoints(indicators.sma50));
    }

    if (activeIndicators.ema12 && indicators.ema12.length > 0) {
      const s = chart.addLineSeries({
        color: "#A78BFA",
        lineWidth: 1,
        title: "EMA 12",
      });
      s.setData(toLinePoints(indicators.ema12));
    }

    if (activeIndicators.vwap && indicators.vwap.length > 0) {
      const s = chart.addLineSeries({
        color: "#EC4899",
        lineWidth: 1,
        lineStyle: 2,
        title: "VWAP",
      });
      s.setData(toLinePoints(indicators.vwap));
    }

    if (activeIndicators.bollinger && indicators.bollinger.length > 0) {
      const upper = chart.addLineSeries({
        color: "rgba(6, 182, 212, 0.7)",
        lineWidth: 1,
        title: "BB Upper",
      });
      const lower = chart.addLineSeries({
        color: "rgba(6, 182, 212, 0.7)",
        lineWidth: 1,
        title: "BB Lower",
      });
      upper.setData(
        indicators.bollinger
          .filter((b): b is { time: number; upper: number; middle: number | null; lower: number | null } => b.upper !== null)
          .map((b) => ({ time: b.time as UTCTimestamp, value: b.upper }))
      );
      lower.setData(
        indicators.bollinger
          .filter((b): b is { time: number; upper: number | null; middle: number | null; lower: number } => b.lower !== null)
          .map((b) => ({ time: b.time as UTCTimestamp, value: b.lower }))
      );
    }

    chart.timeScale().fitContent();

    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        chart.applyOptions({ width: entry.contentRect.width });
      }
    });
    observer.observe(container);

    return () => {
      observer.disconnect();
      candleSeriesRef.current = null;
      chart.remove();
    };
  }, [candles, indicators, activeIndicators]);

  // Smoothly update the latest candle when a real-time WebSocket tick arrives
  useEffect(() => {
    const series = candleSeriesRef.current;
    const lastBar = lastCandleRef.current;
    if (!series || !lastBar || !liveQuote) return;
    const price = liveQuote.last_price;
    if (!Number.isFinite(price) || price <= 0) return;

    const updatedBar: CandleBar = {
      ...lastBar,
      high: Math.max(lastBar.high, price),
      low: Math.min(lastBar.low, price),
      close: price,
    };
    lastCandleRef.current = updatedBar;
    series.update({
      time: updatedBar.time as UTCTimestamp,
      open: updatedBar.open,
      high: updatedBar.high,
      low: updatedBar.low,
      close: updatedBar.close,
    });
  }, [liveQuote]);

  useEffect(() => {
    const container = rsiContainerRef.current;
    if (!container || !activeIndicators.rsi14 || indicators.rsi14.length === 0) {
      return;
    }

    const chart = createChart(container, {
      layout: {
        background: { type: ColorType.Solid, color: "#0E1525" },
        textColor: "#94A3B8",
      },
      grid: {
        vertLines: { color: "#1E293B" },
        horzLines: { color: "#1E293B" },
      },
      rightPriceScale: { borderColor: "#1E293B" },
      timeScale: { borderColor: "#1E293B", timeVisible: true },
      width: container.clientWidth,
      height: 150,
    });

    const rsiSeries = chart.addLineSeries({
      color: "#22D3EE",
      lineWidth: 2,
      title: "RSI (14)",
    });
    rsiSeries.setData(toLinePoints(indicators.rsi14));
    rsiSeries.createPriceLine({
      price: 70,
      color: "rgba(244, 63, 94, 0.55)",
      lineWidth: 1,
      lineStyle: 2,
      title: "Overbought (70)",
    });
    rsiSeries.createPriceLine({
      price: 30,
      color: "rgba(16, 185, 129, 0.55)",
      lineWidth: 1,
      lineStyle: 2,
      title: "Oversold (30)",
    });

    chart.timeScale().fitContent();
    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        chart.applyOptions({ width: entry.contentRect.width });
      }
    });
    observer.observe(container);

    return () => {
      observer.disconnect();
      chart.remove();
    };
  }, [indicators.rsi14, activeIndicators.rsi14]);

  useEffect(() => {
    const container = macdContainerRef.current;
    if (!container || !activeIndicators.macd || indicators.macd.length === 0) {
      return;
    }

    const chart = createChart(container, {
      layout: {
        background: { type: ColorType.Solid, color: "#0E1525" },
        textColor: "#94A3B8",
      },
      grid: {
        vertLines: { color: "#1E293B" },
        horzLines: { color: "#1E293B" },
      },
      rightPriceScale: { borderColor: "#1E293B" },
      timeScale: { borderColor: "#1E293B", timeVisible: true },
      width: container.clientWidth,
      height: 150,
    });

    const histSeries = chart.addHistogramSeries({ title: "MACD Hist" });
    histSeries.setData(
      indicators.macd
        .filter((m): m is { time: number; macd: number | null; signal: number | null; histogram: number } => m.histogram !== null)
        .map((m) => ({
          time: m.time as UTCTimestamp,
          value: m.histogram,
          color:
            m.histogram >= 0
              ? "rgba(16, 185, 129, 0.6)"
              : "rgba(244, 63, 94, 0.6)",
        }))
    );

    const macdLine = chart.addLineSeries({
      color: "#3B82F6",
      lineWidth: 2,
      title: "MACD",
    });
    macdLine.setData(
      indicators.macd
        .filter((m): m is { time: number; macd: number; signal: number | null; histogram: number | null } => m.macd !== null)
        .map((m) => ({ time: m.time as UTCTimestamp, value: m.macd }))
    );

    const sigLine = chart.addLineSeries({
      color: "#F59E0B",
      lineWidth: 1,
      title: "Signal",
    });
    sigLine.setData(
      indicators.macd
        .filter((m): m is { time: number; macd: number | null; signal: number; histogram: number | null } => m.signal !== null)
        .map((m) => ({ time: m.time as UTCTimestamp, value: m.signal }))
    );

    chart.timeScale().fitContent();
    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        chart.applyOptions({ width: entry.contentRect.width });
      }
    });
    observer.observe(container);

    return () => {
      observer.disconnect();
      chart.remove();
    };
  }, [indicators.macd, activeIndicators.macd]);

  return (
    <div className="space-y-3">
      <div
        ref={mainContainerRef}
        className="w-full rounded-xl overflow-hidden border border-borderSubtle bg-panel"
      />
      {activeIndicators.rsi14 && (
        <div>
          <p className="text-[11px] font-mono text-slate-400 mb-1">
            RSI (14) — Momentum Oscillator
          </p>
          <div
            ref={rsiContainerRef}
            className="w-full rounded-xl overflow-hidden border border-borderSubtle bg-panel"
          />
        </div>
      )}
      {activeIndicators.macd && (
        <div>
          <p className="text-[11px] font-mono text-slate-400 mb-1">
            MACD (12, 26, 9) — Trend &amp; Momentum
          </p>
          <div
            ref={macdContainerRef}
            className="w-full rounded-xl overflow-hidden border border-borderSubtle bg-panel"
          />
        </div>
      )}
    </div>
  );
}
