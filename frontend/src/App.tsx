import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ErrorBoundary } from "./components/common/ErrorBoundary";
import { AppShell } from "./components/layout/AppShell";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AccountOverviewPage } from "./pages/AccountOverviewPage";
import { AuthPage } from "./pages/AuthPage";
import { DemoTradingPage } from "./pages/DemoTradingPage";
import { ForecastLabPage } from "./pages/ForecastLabPage";
import { ForumsPage } from "./pages/ForumsPage";
import { LiveBrokerPage } from "./pages/LiveBrokerPage";
import { MarketsPage } from "./pages/MarketsPage";
import { NewsSentimentPage } from "./pages/NewsSentimentPage";
import { ScreenerWatchlistsPage } from "./pages/ScreenerWatchlistsPage";
import { SystemStatusPage } from "./pages/SystemStatusPage";
import { fetchHealth, fetchSystemInfo } from "./services/api";
import type { HealthResponse, SystemInfoResponse } from "./types/system";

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
      <Routes>
        <Route path="/markets" element={<MarketsPage />} />
        <Route path="/trading" element={<DemoTradingPage />} />
        <Route path="/ai" element={<ForecastLabPage />} />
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
    </AppShell>
  );
}

export function App() {
  return (
    <ErrorBoundary>
      <BrowserRouter>
        <AuthProvider>
          <AuthenticatedTerminal />
        </AuthProvider>
      </BrowserRouter>
    </ErrorBoundary>
  );
}

export default App;
