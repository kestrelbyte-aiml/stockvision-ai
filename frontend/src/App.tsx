import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ErrorBoundary } from "./components/common/ErrorBoundary";
import { SkeletonCard } from "./components/common/SkeletonCard";
import { AppShell } from "./components/layout/AppShell";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { ToastProvider } from "./context/ToastContext";
import { AuthPage } from "./pages/AuthPage";
import { fetchHealth, fetchSystemInfo } from "./services/api";
import type { HealthResponse, SystemInfoResponse } from "./types/system";

const DashboardPage = lazy(() =>
  import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage }))
);
const MarketsPage = lazy(() =>
  import("./pages/MarketsPage").then((m) => ({ default: m.MarketsPage }))
);
const StockDetailPage = lazy(() =>
  import("./pages/StockDetailPage").then((m) => ({ default: m.StockDetailPage }))
);
const CompareStocksPage = lazy(() =>
  import("./pages/CompareStocksPage").then((m) => ({
    default: m.CompareStocksPage,
  }))
);
const DemoTradingPage = lazy(() =>
  import("./pages/DemoTradingPage").then((m) => ({ default: m.DemoTradingPage }))
);
const ForecastLabPage = lazy(() =>
  import("./pages/ForecastLabPage").then((m) => ({ default: m.ForecastLabPage }))
);
const PredictionIntelligencePage = lazy(() =>
  import("./pages/PredictionIntelligencePage").then((m) => ({
    default: m.PredictionIntelligencePage,
  }))
);
const QuantLabPage = lazy(() =>
  import("./pages/QuantLabPage").then((m) => ({ default: m.QuantLabPage }))
);
const PortfoliosPage = lazy(() =>
  import("./pages/PortfoliosPage").then((m) => ({ default: m.PortfoliosPage }))
);
const JournalPage = lazy(() =>
  import("./pages/JournalPage").then((m) => ({ default: m.JournalPage }))
);
const AlertsPage = lazy(() =>
  import("./pages/AlertsPage").then((m) => ({ default: m.AlertsPage }))
);
const AssistantPage = lazy(() =>
  import("./pages/AssistantPage").then((m) => ({ default: m.AssistantPage }))
);
const ScreenerWatchlistsPage = lazy(() =>
  import("./pages/ScreenerWatchlistsPage").then((m) => ({
    default: m.ScreenerWatchlistsPage,
  }))
);
const NewsSentimentPage = lazy(() =>
  import("./pages/NewsSentimentPage").then((m) => ({
    default: m.NewsSentimentPage,
  }))
);
const ForumsPage = lazy(() =>
  import("./pages/ForumsPage").then((m) => ({ default: m.ForumsPage }))
);
const LiveBrokerPage = lazy(() =>
  import("./pages/LiveBrokerPage").then((m) => ({ default: m.LiveBrokerPage }))
);
const AccountOverviewPage = lazy(() =>
  import("./pages/AccountOverviewPage").then((m) => ({
    default: m.AccountOverviewPage,
  }))
);
const SystemStatusPage = lazy(() =>
  import("./pages/SystemStatusPage").then((m) => ({
    default: m.SystemStatusPage,
  }))
);

function RouteFallback() {
  return (
    <div className="max-w-7xl mx-auto space-y-4">
      <SkeletonCard rows={3} />
      <SkeletonCard rows={5} />
    </div>
  );
}

function AuthenticatedTerminal() {
  const { isAuthenticated, initializing } = useAuth();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [systemInfo, setSystemInfo] = useState<SystemInfoResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [healthRes, infoRes] = await Promise.all([
        fetchHealth(),
        fetchSystemInfo(),
      ]);
      setHealth(healthRes);
      setSystemInfo(infoRes);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Failed to reach backend API";
      setError(message);
      setHealth(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  if (initializing) {
    return (
      <div className="min-h-screen bg-canvas text-slate-300 flex items-center justify-center text-sm">
        Restoring STOCKVISION AI session...
      </div>
    );
  }

  if (!isAuthenticated) {
    return <AuthPage />;
  }

  return (
    <AppShell
      backendHealthy={health ? health.status === "ok" : error ? false : null}
      databaseConnected={
        health ? health.database_connected : error ? false : null
      }
    >
      <Suspense fallback={<RouteFallback />}>
        <Routes>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/markets" element={<MarketsPage />} />
          <Route path="/stocks/:exchange/:symbol" element={<StockDetailPage />} />
          <Route path="/compare" element={<CompareStocksPage />} />
          <Route path="/trading" element={<DemoTradingPage />} />
          <Route path="/ai" element={<ForecastLabPage />} />
          <Route path="/predictions" element={<PredictionIntelligencePage />} />
          <Route path="/quant" element={<QuantLabPage />} />
          <Route path="/portfolios" element={<PortfoliosPage />} />
          <Route path="/journal" element={<JournalPage />} />
          <Route path="/alerts" element={<AlertsPage />} />
          <Route path="/assistant" element={<AssistantPage />} />
          <Route path="/screener" element={<ScreenerWatchlistsPage />} />
          <Route path="/news" element={<NewsSentimentPage />} />
          <Route path="/forums" element={<ForumsPage />} />
          <Route path="/broker" element={<LiveBrokerPage />} />
          <Route path="/accounts" element={<AccountOverviewPage />} />
          <Route
            path="/system"
            element={
              <SystemStatusPage
                health={health}
                systemInfo={systemInfo}
                loading={loading}
                error={error}
                onRefresh={() => void loadStatus()}
              />
            }
          />
          <Route path="*" element={<Navigate to="/markets" replace />} />
        </Routes>
      </Suspense>
    </AppShell>
  );
}

export function App() {
  return (
    <ErrorBoundary>
      <ThemeProvider>
        <ToastProvider>
          <BrowserRouter>
            <AuthProvider>
              <AuthenticatedTerminal />
            </AuthProvider>
          </BrowserRouter>
        </ToastProvider>
      </ThemeProvider>
    </ErrorBoundary>
  );
}

export default App;
