import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  BarChart3,
  BrainCircuit,
  Briefcase,
  Filter,
  Lock,
  LogOut,
  MessageSquare,
  Newspaper,
  ShieldAlert,
  ShieldCheck,
  Wallet,
} from "lucide-react";
import { LiveTickerTape } from "../common/LiveTickerTape";
import { useAuth } from "../../context/AuthContext";
import { formatMoney } from "../../utils/format";

interface AppShellProps {
  children: ReactNode;
  backendHealthy: boolean | null;
  databaseConnected: boolean | null;
}

interface NavItem {
  label: string;
  to?: string;
  phase: number;
  icon: typeof Activity;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Markets & Charts", to: "/markets", phase: 3, icon: BarChart3 },
  { label: "Demo Trading (₹10L)", to: "/trading", phase: 5, icon: Briefcase },
  { label: "AI Forecast Lab", to: "/ai", phase: 6, icon: BrainCircuit },
  { label: "Screener & Watchlists", to: "/screener", phase: 4, icon: Filter },
  { label: "News & Sentiment", to: "/news", phase: 4, icon: Newspaper },
  { label: "Trader Forums", to: "/forums", phase: 9, icon: MessageSquare },
  { label: "Live Broker Gateway", to: "/broker", phase: 7, icon: ShieldCheck },
  { label: "Accounts & Isolation", to: "/accounts", phase: 2, icon: Wallet },
  { label: "System & Architecture", to: "/system", phase: 1, icon: Activity },
];

export function AppShell({
  children,
  backendHealthy,
  databaseConnected,
}: AppShellProps) {
  const { user, accounts, activeAccount, switchingAccount, selectAccount, logout } =
    useAuth();
  const isDemo = activeAccount?.account_type !== "LIVE";

  return (
    <div className="min-h-screen bg-canvas text-slate-100 flex flex-col">
      {/* Unmistakable Account Mode & Isolation Banner */}
      <div
        className={`border-b px-4 py-2 flex flex-wrap items-center justify-between gap-3 text-xs ${
          isDemo
            ? "bg-accentBlue/10 border-accentBlue/30"
            : "bg-accentRose/15 border-accentRose/40"
        }`}
      >
        <div className="flex flex-wrap items-center gap-2.5">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 font-semibold border ${
              isDemo
                ? "bg-accentBlue/20 text-accentBlue border-accentBlue/40"
                : "bg-accentRose/20 text-rose-200 border-accentRose/50"
            }`}
          >
            {isDemo ? (
              <Wallet className="h-3.5 w-3.5" />
            ) : (
              <ShieldAlert className="h-3.5 w-3.5" />
            )}
            {isDemo ? "DEMO MODE • PAPER TRADING" : "LIVE BROKER MODE • REAL CAPITAL"}
          </span>

          {activeAccount && (
            <span className="font-mono text-slate-200 tabular-nums">
              Balance:{" "}
              <strong>
                {formatMoney(activeAccount.cash_balance, activeAccount.currency)}
              </strong>
              {!isDemo &&
                ` • Broker: ${activeAccount.broker_connection?.status ?? "DISCONNECTED"}`}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Mode Switcher */}
          {accounts.length > 0 && (
            <div className="flex items-center gap-1 rounded-lg bg-panel border border-borderSubtle p-0.5">
              {accounts.map((acc) => {
                const selected = acc.id === activeAccount?.id;
                return (
                  <button
                    key={acc.id}
                    type="button"
                    disabled={selected || switchingAccount}
                    onClick={() => void selectAccount(acc.id)}
                    className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition ${
                      selected
                        ? acc.account_type === "DEMO"
                          ? "bg-accentBlue text-white"
                          : "bg-accentRose text-white"
                        : "text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    {acc.account_type}
                  </button>
                );
              })}
            </div>
          )}

          {/* API / DB Telemetry */}
          <div className="hidden sm:flex items-center gap-2.5 font-mono text-[11px]">
            <span className="inline-flex items-center gap-1.5 text-slate-300">
              <span
                className={`h-2 w-2 rounded-full ${
                  backendHealthy === true
                    ? "bg-accentEmerald"
                    : backendHealthy === false
                      ? "bg-accentRose"
                      : "bg-accentAmber"
                }`}
              />
              API
            </span>
            <span className="inline-flex items-center gap-1.5 text-slate-300">
              <span
                className={`h-2 w-2 rounded-full ${
                  databaseConnected === true
                    ? "bg-accentEmerald"
                    : databaseConnected === false
                      ? "bg-accentRose"
                      : "bg-accentAmber"
                }`}
              />
              DB
            </span>
          </div>

          {/* User + Sign Out */}
          {user && (
            <div className="flex items-center gap-2 pl-2 border-l border-borderSubtle">
              <span className="text-slate-300 hidden md:inline">
                {user.full_name}
              </span>
              <button
                type="button"
                onClick={logout}
                title="Sign Out"
                className="inline-flex items-center gap-1 rounded-md bg-panel hover:bg-elevated border border-borderSubtle px-2.5 py-1 text-[11px] text-slate-300 transition"
              >
                <LogOut className="h-3 w-3" />
                Sign Out
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Live Market Ticker Tape */}
      <LiveTickerTape />

      <div className="flex flex-1 min-h-0 flex-col md:flex-row">
        {/* Mobile Horizontal Navigation */}
        <nav className="flex md:hidden items-center gap-1.5 overflow-x-auto bg-panel border-b border-borderSubtle px-3 py-2">
          {NAV_ITEMS.filter((item) => item.to).map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.label}
                to={item.to!}
                className={({ isActive }) =>
                  `shrink-0 inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[11px] font-medium transition ${
                    isActive
                      ? "bg-accentBlue/20 text-accentBlue border border-accentBlue/30"
                      : "text-slate-300 bg-canvas border border-borderSubtle"
                  }`
                }
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        {/* Sidebar */}
        <aside className="hidden md:flex w-64 flex-col bg-panel border-r border-borderSubtle p-4">
          <div className="mb-6">
            <div className="flex items-center gap-2.5">
              <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-accentBlue to-accentCyan flex items-center justify-center font-bold text-white shadow-sm">
                SV
              </div>
              <div>
                <h1 className="text-sm font-semibold tracking-wide text-white">
                  STOCKVISION AI
                </h1>
                <p className="text-[11px] text-slate-400">
                  v1.0 • Production Terminal
                </p>
              </div>
            </div>
          </div>

          <nav className="space-y-1 flex-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              if (item.to) {
                return (
                  <NavLink
                    key={item.label}
                    to={item.to}
                    className={({ isActive }) =>
                      `flex items-center justify-between rounded-lg px-3 py-2 text-xs font-medium transition ${
                        isActive
                          ? "bg-accentBlue/15 text-accentBlue border border-accentBlue/30"
                          : "text-slate-300 hover:bg-elevated/60"
                      }`
                    }
                  >
                    <span className="flex items-center gap-2.5">
                      <Icon className="h-4 w-4" />
                      {item.label}
                    </span>
                  </NavLink>
                );
              }
              return (
                <div
                  key={item.label}
                  className="flex items-center justify-between rounded-lg px-3 py-2 text-xs font-medium text-slate-400 opacity-75 cursor-not-allowed"
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </span>
                  <span className="inline-flex items-center gap-1 text-[10px] text-slate-500 font-mono">
                    <Lock className="h-3 w-3" />P{item.phase}
                  </span>
                </div>
              );
            })}
          </nav>

          <div className="mt-4 rounded-lg bg-elevated/60 border border-borderSubtle p-3 text-[11px] text-slate-400 leading-relaxed">
            <p className="font-semibold text-slate-200 mb-1">
              Data Integrity Rule
            </p>
            No synthetic or simulated market prices are displayed as real
            exchange quotes.
          </div>
        </aside>

        {/* Main Workspace */}
        <main className="flex-1 p-5 md:p-8 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
}
