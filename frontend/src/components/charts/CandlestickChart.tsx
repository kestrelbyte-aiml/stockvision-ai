import {
  forwardRef,
  memo,
  useEffect,
  useImperativeHandle,
  useRef,
} from "react";
import {
  ColorType,
  CrosshairMode,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type SeriesMarker,
  type UTCTimestamp,
} from "lightweight-charts";
import { useTheme } from "../../context/ThemeContext";
import type {
  CandleBar,
  IndicatorBundle,
  MarketQuote,
} from "../../types/markets";

export type ChartSeriesStyle =
  | "CANDLESTICK"
  | "HEIKIN_ASHI"
  | "OHLC"
  | "LINE"
  | "AREA";

export interface ActiveIndicators {
  sma20: boolean;
  sma50: boolean;
  ema12: boolean;
  ema26: boolean;
  bollinger: boolean;
  vwap: boolean;
  rsi14: boolean;
  macd: boolean;
  fibonacci: boolean;
  supportResistance: boolean;
  maCrossovers: boolean;
}

export interface ComparisonOverlay {
  label: string;
  color: string;
  points: { time: number; value: number | null }[];
}

export interface TrendlineAnchor {
  time: number;
  price: number;
}

export interface ChartStudioHandle {
  exportPng: (filename?: string) => void;
}

interface CandlestickChartProps {
  candles: CandleBar[];
  indicators: IndicatorBundle;
  activeIndicators: ActiveIndicators;
  chartType?: ChartSeriesStyle;
  interval?: string;
  liveQuote?: MarketQuote | null;
  comparisonSeries?: ComparisonOverlay[];
  trendlinePoints?: [TrendlineAnchor, TrendlineAnchor] | null;
  drawingMode?: boolean;
  onSelectTrendPoint?: (pt: TrendlineAnchor) => void;
}

const INTERVAL_TO_SECONDS: Record<string, number> = {
  "1m": 60,
  "5m": 300,
  "15m": 900,
  "1h": 3600,
  "1d": 86400,
  "1wk": 604800,
  "1mo": 2592000,
};

function toLinePoints(
  points: { time: number; value: number | null }[]
): { time: UTCTimestamp; value: number }[] {
  return points
    .filter((p): p is { time: number; value: number } => p.value !== null)
    .map((p) => ({ time: p.time as UTCTimestamp, value: p.value }));
}

function toHeikinAshi(candles: CandleBar[]): CandleBar[] {
  if (candles.length === 0) return [];
  const res: CandleBar[] = [];
  let prevOpen = candles[0].open;
  let prevClose = (candles[0].open + candles[0].high + candles[0].low + candles[0].close) / 4;

  for (let i = 0; i < candles.length; i++) {
    const c = candles[i];
    const haClose = (c.open + c.high + c.low + c.close) / 4;
    const haOpen = i === 0 ? c.open : (prevOpen + prevClose) / 2;
    const haHigh = Math.max(c.high, haOpen, haClose);
    const haLow = Math.min(c.low, haOpen, haClose);
    res.push({
      time: c.time,
      open: Number(haOpen.toFixed(4)),
      high: Number(haHigh.toFixed(4)),
      low: Number(haLow.toFixed(4)),
      close: Number(haClose.toFixed(4)),
      volume: c.volume,
    });
    prevOpen = haOpen;
    prevClose = haClose;
  }
  return res;
}

const EMPTY_COMPARISON: ComparisonOverlay[] = [];

export const CandlestickChart = memo(
  forwardRef<ChartStudioHandle, CandlestickChartProps>(
    function CandlestickChart(
      {
        candles,
        indicators,
        activeIndicators,
        chartType = "CANDLESTICK",
        interval = "1d",
        liveQuote,
        comparisonSeries = EMPTY_COMPARISON,
        trendlinePoints = null,
        drawingMode = false,
        onSelectTrendPoint,
      },
      ref
    ) {
      const { theme } = useTheme();
      const isLight = theme === "light";

      const mainContainerRef = useRef<HTMLDivElement | null>(null);
      const rsiContainerRef = useRef<HTMLDivElement | null>(null);
      const macdContainerRef = useRef<HTMLDivElement | null>(null);
      const chartInstanceRef = useRef<IChartApi | null>(null);
      const primarySeriesRef = useRef<
        | ISeriesApi<"Candlestick">
        | ISeriesApi<"Bar">
        | ISeriesApi<"Line">
        | ISeriesApi<"Area">
        | null
      >(null);
      const lastCandleRef = useRef<CandleBar | null>(null);
      const lastHaRef = useRef<{ open: number; close: number } | null>(null);
      const trendClickRef = useRef(onSelectTrendPoint);
      trendClickRef.current = onSelectTrendPoint;

    useImperativeHandle(ref, () => ({
      exportPng: (filename = "stockvision_chart.png") => {
        const chart = chartInstanceRef.current;
        if (!chart) return;
        const canvas = chart.takeScreenshot();
        const link = document.createElement("a");
        link.download = filename;
        link.href = canvas.toDataURL("image/png");
        link.click();
      },
    }));

    useEffect(() => {
      const container = mainContainerRef.current;
      if (!container || candles.length === 0) return;

      const bgColor = isLight ? "#FFFFFF" : "#0E1525";
      const textColor = isLight ? "#334155" : "#94A3B8";
      const gridColor = isLight ? "#E2E8F0" : "#1E293B";

      const chart: IChartApi = createChart(container, {
        layout: {
          background: { type: ColorType.Solid, color: bgColor },
          textColor,
        },
        grid: {
          vertLines: { color: gridColor },
          horzLines: { color: gridColor },
        },
        crosshair: { mode: CrosshairMode.Normal },
        rightPriceScale: { borderColor: gridColor },
        timeScale: {
          borderColor: gridColor,
          timeVisible: true,
          secondsVisible: false,
        },
        width: container.clientWidth,
        height: 430,
      });
      chartInstanceRef.current = chart;

      const displayCandles =
        chartType === "HEIKIN_ASHI" ? toHeikinAshi(candles) : candles;

      let primarySeries:
        | ISeriesApi<"Candlestick">
        | ISeriesApi<"Bar">
        | ISeriesApi<"Line">
        | ISeriesApi<"Area">;

      if (chartType === "LINE") {
        const line = chart.addLineSeries({
          color: "#3B82F6",
          lineWidth: 2,
          priceLineVisible: true,
          lastValueVisible: true,
        });
        line.setData(
          displayCandles.map((c) => ({
            time: c.time as UTCTimestamp,
            value: c.close,
          }))
        );
        primarySeries = line;
      } else if (chartType === "AREA") {
        const area = chart.addAreaSeries({
          lineColor: "#06B6D4",
          topColor: "rgba(6, 182, 212, 0.35)",
          bottomColor: "rgba(6, 182, 212, 0.02)",
          lineWidth: 2,
          priceLineVisible: true,
          lastValueVisible: true,
        });
        area.setData(
          displayCandles.map((c) => ({
            time: c.time as UTCTimestamp,
            value: c.close,
          }))
        );
        primarySeries = area;
      } else if (chartType === "OHLC") {
        const ohlc = chart.addBarSeries({
          upColor: "#10B981",
          downColor: "#F43F5E",
          priceLineVisible: true,
          lastValueVisible: true,
        });
        ohlc.setData(
          displayCandles.map((c) => ({
            time: c.time as UTCTimestamp,
            open: c.open,
            high: c.high,
            low: c.low,
            close: c.close,
          }))
        );
        primarySeries = ohlc;
      } else {
        const cs = chart.addCandlestickSeries({
          upColor: "#10B981",
          downColor: "#F43F5E",
          borderVisible: false,
          wickUpColor: "#10B981",
          wickDownColor: "#F43F5E",
          priceLineVisible: true,
          lastValueVisible: true,
        });
        cs.setData(
          displayCandles.map((c) => ({
            time: c.time as UTCTimestamp,
            open: c.open,
            high: c.high,
            low: c.low,
            close: c.close,
          }))
        );
        primarySeries = cs;
      }

      primarySeriesRef.current = primarySeries;
      lastCandleRef.current = candles[candles.length - 1] ?? null;
      const lastDisp = displayCandles[displayCandles.length - 1];
      lastHaRef.current = lastDisp
        ? { open: lastDisp.open, close: lastDisp.close }
        : null;

      // Volume Histogram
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

      // Moving Averages & Overlays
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

      if (activeIndicators.ema26 && indicators.ema26.length > 0) {
        const s = chart.addLineSeries({
          color: "#FB923C",
          lineWidth: 1,
          title: "EMA 26",
        });
        s.setData(toLinePoints(indicators.ema26));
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
          color: "rgba(6, 182, 212, 0.75)",
          lineWidth: 1,
          title: "BB Upper",
        });
        const lower = chart.addLineSeries({
          color: "rgba(6, 182, 212, 0.75)",
          lineWidth: 1,
          title: "BB Lower",
        });
        upper.setData(
          indicators.bollinger
            .filter(
              (
                b
              ): b is {
                time: number;
                upper: number;
                middle: number | null;
                lower: number | null;
              } => b.upper !== null
            )
            .map((b) => ({ time: b.time as UTCTimestamp, value: b.upper }))
        );
        lower.setData(
          indicators.bollinger
            .filter(
              (
                b
              ): b is {
                time: number;
                upper: number | null;
                middle: number | null;
                lower: number;
              } => b.lower !== null
            )
            .map((b) => ({ time: b.time as UTCTimestamp, value: b.lower }))
        );
      }

      // Fibonacci Retracement levels over visible window High/Low
      if (activeIndicators.fibonacci && candles.length >= 10) {
        const swingHigh = Math.max(...candles.map((c) => c.high));
        const swingLow = Math.min(...candles.map((c) => c.low));
        const diff = swingHigh - swingLow;
        const ratios = [
          { r: 0, label: "Fib 0%", color: "rgba(148, 163, 184, 0.55)" },
          { r: 0.236, label: "Fib 23.6%", color: "rgba(56, 189, 248, 0.55)" },
          { r: 0.382, label: "Fib 38.2%", color: "rgba(16, 185, 129, 0.55)" },
          { r: 0.5, label: "Fib 50.0%", color: "rgba(245, 158, 11, 0.65)" },
          { r: 0.618, label: "Fib 61.8%", color: "rgba(244, 63, 94, 0.65)" },
          { r: 1, label: "Fib 100%", color: "rgba(148, 163, 184, 0.55)" },
        ];
        for (const item of ratios) {
          primarySeries.createPriceLine({
            price: swingHigh - diff * item.r,
            color: item.color,
            lineWidth: 1,
            lineStyle: 2,
            title: item.label,
          });
        }
      }

      // Support & Resistance automated pivot levels
      if (activeIndicators.supportResistance && candles.length >= 20) {
        const recent = candles.slice(-60);
        const resLevel = Math.max(...recent.map((c) => c.high));
        const supLevel = Math.min(...recent.map((c) => c.low));
        const midClose = recent[recent.length - 1].close;
        primarySeries.createPriceLine({
          price: resLevel,
          color: "rgba(244, 63, 94, 0.8)",
          lineWidth: 2,
          lineStyle: 0,
          title: "Resistance",
        });
        primarySeries.createPriceLine({
          price: supLevel,
          color: "rgba(16, 185, 129, 0.8)",
          lineWidth: 2,
          lineStyle: 0,
          title: "Support",
        });
        if (Math.abs(resLevel - midClose) > 0 && Math.abs(midClose - supLevel) > 0) {
          primarySeries.createPriceLine({
            price: (resLevel + supLevel) / 2,
            color: "rgba(148, 163, 184, 0.45)",
            lineWidth: 1,
            lineStyle: 3,
            title: "Pivot Mid",
          });
        }
      }

      // MA Crossover markers (SMA20 crossing SMA50)
      if (
        activeIndicators.maCrossovers &&
        indicators.sma20.length > 0 &&
        indicators.sma50.length > 0
      ) {
        const s20 = new Map(indicators.sma20.map((p) => [p.time, p.value]));
        const s50 = new Map(indicators.sma50.map((p) => [p.time, p.value]));
        const markers: SeriesMarker<UTCTimestamp>[] = [];
        let prevDiff: number | null = null;
        for (const c of candles) {
          const v20 = s20.get(c.time);
          const v50 = s50.get(c.time);
          if (v20 !== undefined && v20 !== null && v50 !== undefined && v50 !== null) {
            const diff = v20 - v50;
            if (prevDiff !== null) {
              if (prevDiff <= 0 && diff > 0) {
                markers.push({
                  time: c.time as UTCTimestamp,
                  position: "belowBar",
                  color: "#10B981",
                  shape: "arrowUp",
                  text: "Golden Cross",
                });
              } else if (prevDiff >= 0 && diff < 0) {
                markers.push({
                  time: c.time as UTCTimestamp,
                  position: "aboveBar",
                  color: "#F43F5E",
                  shape: "arrowDown",
                  text: "Death Cross",
                });
              }
            }
            prevDiff = diff;
          }
        }
        primarySeries.setMarkers(markers);
      }

      // User-drawn Trendline overlay
      if (trendlinePoints) {
        const [a, b] =
          trendlinePoints[0].time <= trendlinePoints[1].time
            ? trendlinePoints
            : [trendlinePoints[1], trendlinePoints[0]];
        const tl = chart.addLineSeries({
          color: "#FACC15",
          lineWidth: 2,
          title: "Trendline",
        });
        tl.setData([
          { time: a.time as UTCTimestamp, value: a.price },
          { time: b.time as UTCTimestamp, value: b.price },
        ]);
      }

      // Multi-symbol comparison normalized % series on left price scale
      if (comparisonSeries.length > 0) {
        chart.applyOptions({
          leftPriceScale: { visible: true, borderColor: gridColor },
        });
        for (const comp of comparisonSeries) {
          const cs = chart.addLineSeries({
            color: comp.color,
            lineWidth: 2,
            priceScaleId: "left",
            title: comp.label,
          });
          cs.setData(toLinePoints(comp.points));
        }
      }

      if (drawingMode) {
        chart.subscribeClick((param) => {
          if (!param.time || !param.point || !trendClickRef.current) return;
          const price = primarySeries.coordinateToPrice(param.point.y);
          if (price !== null && Number.isFinite(price)) {
            trendClickRef.current({
              time: Number(param.time),
              price: Number(price.toFixed(4)),
            });
          }
        });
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
        primarySeriesRef.current = null;
        chartInstanceRef.current = null;
        chart.remove();
      };
    }, [
      candles,
      indicators,
      activeIndicators,
      chartType,
      isLight,
      comparisonSeries,
      trendlinePoints,
      drawingMode,
    ]);

    // Real-time TradingView-style tick update & new candle rollover across all chart styles
    useEffect(() => {
      const series = primarySeriesRef.current;
      const lastBar = lastCandleRef.current;
      if (!series || !lastBar || !liveQuote) return;
      const price = liveQuote.last_price;
      if (!Number.isFinite(price) || price <= 0) return;

      const sec = INTERVAL_TO_SECONDS[interval] ?? 86400;
      const parsedTs = Math.floor(new Date(liveQuote.as_of_utc).getTime() / 1000);
      const quoteBucket = Number.isFinite(parsedTs)
        ? Math.floor(parsedTs / sec) * sec
        : lastBar.time;

      const isNewCandle = sec < 86400 && quoteBucket > lastBar.time;
      const updatedBar: CandleBar = isNewCandle
        ? {
            time: quoteBucket,
            open: lastBar.close,
            high: Math.max(lastBar.close, price),
            low: Math.min(lastBar.close, price),
            close: price,
            volume: 0,
          }
        : {
            ...lastBar,
            high: Math.max(lastBar.high, price),
            low: Math.min(lastBar.low, price),
            close: price,
          };

      lastCandleRef.current = updatedBar;

      if (chartType === "LINE" || chartType === "AREA") {
        (series as ISeriesApi<"Line">).update({
          time: updatedBar.time as UTCTimestamp,
          value: updatedBar.close,
        });
      } else if (chartType === "HEIKIN_ASHI") {
        const prev = lastHaRef.current ?? {
          open: updatedBar.open,
          close: updatedBar.close,
        };
        const haClose =
          (updatedBar.open +
            updatedBar.high +
            updatedBar.low +
            updatedBar.close) /
          4;
        const haOpen = isNewCandle
          ? (prev.open + prev.close) / 2
          : prev.open;
        if (isNewCandle) {
          lastHaRef.current = { open: haOpen, close: haClose };
        }
        (series as ISeriesApi<"Candlestick">).update({
          time: updatedBar.time as UTCTimestamp,
          open: haOpen,
          high: Math.max(updatedBar.high, haOpen, haClose),
          low: Math.min(updatedBar.low, haOpen, haClose),
          close: haClose,
        });
      } else {
        (series as ISeriesApi<"Candlestick">).update({
          time: updatedBar.time as UTCTimestamp,
          open: updatedBar.open,
          high: updatedBar.high,
          low: updatedBar.low,
          close: updatedBar.close,
        });
      }
    }, [liveQuote, interval, chartType]);

    useEffect(() => {
      const container = rsiContainerRef.current;
      if (!container || !activeIndicators.rsi14 || indicators.rsi14.length === 0) {
        return;
      }

      const bgColor = isLight ? "#FFFFFF" : "#0E1525";
      const textColor = isLight ? "#334155" : "#94A3B8";
      const gridColor = isLight ? "#E2E8F0" : "#1E293B";

      const chart = createChart(container, {
        layout: {
          background: { type: ColorType.Solid, color: bgColor },
          textColor,
        },
        grid: {
          vertLines: { color: gridColor },
          horzLines: { color: gridColor },
        },
        rightPriceScale: { borderColor: gridColor },
        timeScale: { borderColor: gridColor, timeVisible: true },
        width: container.clientWidth,
        height: 145,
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
    }, [indicators.rsi14, activeIndicators.rsi14, isLight]);

    useEffect(() => {
      const container = macdContainerRef.current;
      if (!container || !activeIndicators.macd || indicators.macd.length === 0) {
        return;
      }

      const bgColor = isLight ? "#FFFFFF" : "#0E1525";
      const textColor = isLight ? "#334155" : "#94A3B8";
      const gridColor = isLight ? "#E2E8F0" : "#1E293B";

      const chart = createChart(container, {
        layout: {
          background: { type: ColorType.Solid, color: bgColor },
          textColor,
        },
        grid: {
          vertLines: { color: gridColor },
          horzLines: { color: gridColor },
        },
        rightPriceScale: { borderColor: gridColor },
        timeScale: { borderColor: gridColor, timeVisible: true },
        width: container.clientWidth,
        height: 145,
      });

      const histSeries = chart.addHistogramSeries({ title: "MACD Hist" });
      histSeries.setData(
        indicators.macd
          .filter(
            (
              m
            ): m is {
              time: number;
              macd: number | null;
              signal: number | null;
              histogram: number;
            } => m.histogram !== null
          )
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
          .filter(
            (
              m
            ): m is {
              time: number;
              macd: number;
              signal: number | null;
              histogram: number | null;
            } => m.macd !== null
          )
          .map((m) => ({ time: m.time as UTCTimestamp, value: m.macd }))
      );

      const sigLine = chart.addLineSeries({
        color: "#F59E0B",
        lineWidth: 1,
        title: "Signal",
      });
      sigLine.setData(
        indicators.macd
          .filter(
            (
              m
            ): m is {
              time: number;
              macd: number | null;
              signal: number;
              histogram: number | null;
            } => m.signal !== null
          )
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
    }, [indicators.macd, activeIndicators.macd, isLight]);

    return (
      <div className="space-y-3">
        <div
          ref={mainContainerRef}
          className={`w-full rounded-xl overflow-hidden border border-borderSubtle bg-panel ${
            drawingMode ? "cursor-crosshair" : ""
          }`}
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
));
