import { useEffect, useRef } from "react";
import {
  ColorType,
  CrosshairMode,
  createChart,
  type UTCTimestamp,
} from "lightweight-charts";
import type {
  ModelForecastResult,
  RecentCandle,
} from "../../types/forecasting";

interface ForecastChartProps {
  history: RecentCandle[];
  lastBarTime: number;
  lastClose: number;
  selectedModel: ModelForecastResult;
  showBacktest: boolean;
}

export function ForecastChart({
  history,
  lastBarTime,
  lastClose,
  selectedModel,
  showBacktest,
}: ForecastChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || history.length === 0) return;

    const chart = createChart(container, {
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
      timeScale: { borderColor: "#1E293B", timeVisible: true },
      width: container.clientWidth,
      height: 400,
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#10B981",
      downColor: "#F43F5E",
      borderVisible: false,
      wickUpColor: "#10B981",
      wickDownColor: "#F43F5E",
    });

    candleSeries.setData(
      history.map((c) => ({
        time: c.time as UTCTimestamp,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      }))
    );

    if (showBacktest && selectedModel.backtest_series.length > 0) {
      const btSeries = chart.addLineSeries({
        color: "#A78BFA",
        lineWidth: 2,
        title: "Validation Pred",
      });
      btSeries.setData(
        selectedModel.backtest_series.map((b) => ({
          time: b.time as UTCTimestamp,
          value: b.predicted_price,
        }))
      );
    }

    if (selectedModel.predictions.length > 0) {
      const anchor = { time: lastBarTime as UTCTimestamp, value: lastClose };

      const predLine = chart.addLineSeries({
        color: "#38BDF8",
        lineWidth: 3,
        title: `${selectedModel.model_type} Forecast`,
      });
      predLine.setData([
        anchor,
        ...selectedModel.predictions.map((p) => ({
          time: p.time as UTCTimestamp,
          value: p.predicted_price,
        })),
      ]);

      const upperLine = chart.addLineSeries({
        color: "rgba(16, 185, 129, 0.7)",
        lineWidth: 1,
        lineStyle: 2,
        title: "Upper 95%",
      });
      upperLine.setData([
        anchor,
        ...selectedModel.predictions.map((p) => ({
          time: p.time as UTCTimestamp,
          value: p.upper_bound,
        })),
      ]);

      const lowerLine = chart.addLineSeries({
        color: "rgba(244, 63, 94, 0.7)",
        lineWidth: 1,
        lineStyle: 2,
        title: "Lower 95%",
      });
      lowerLine.setData([
        anchor,
        ...selectedModel.predictions.map((p) => ({
          time: p.time as UTCTimestamp,
          value: p.lower_bound,
        })),
      ]);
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
      chart.remove();
    };
  }, [history, lastBarTime, lastClose, selectedModel, showBacktest]);

  return (
    <div
      ref={containerRef}
      className="w-full rounded-xl overflow-hidden border border-borderSubtle bg-panel"
    />
  );
}
