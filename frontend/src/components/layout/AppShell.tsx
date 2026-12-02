import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  Award,
  BarChart3,
  Bell,
  BookOpen,
  Bot,
  BrainCircuit,
  Briefcase,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Filter,
  GitCompare,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  Moon,
  Newspaper,
  PieChart,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sun,
  UserCircle2,
  Wallet,
} from "lucide-react";
import { LiveTickerTape } from "../common/LiveTickerTape";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";
import { useToast } from "../../context/ToastContext";
import {
  evaluateAlertsNow,
  fetchNotifications,
  markAllNotificationsRead,
  searchMarketInstruments,
} from "../../services/api";
import type { InstrumentSearchResult } from "../../types/markets";
import type { NotificationItem } from "../../types/quant";
import { formatMoney } from "../../utils/format";

interface AppShellProps {
  children: ReactNode;
  backendHealthy: boolean | null;
  databaseConnected: boolean | null;
}

interface NavGroup {
  heading: string;
  items: { label: string; to: string; icon: typeof Activity }[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    heading: "Markets & Research",
    items: [
      { label: "Market Dashboard", to: "/dashboard", icon: LayoutDashboard },
      { label: "Markets & Chart Studio", to: "/markets", icon: BarChart3 },
      { label: "Stock Screener", to: "/screener", icon: Filter },
      { label: "Compare Stocks", to: "/compare", icon: GitCompare },
      { label: "News Intelligence", to: "/news", icon: Newspaper },
    ],
  },
  {
    heading: "AI & Quantitative Lab",
    items: [
      { label: "AI Forecasting Lab", to: "/ai", icon: BrainCircuit },
      { label: "Prediction Intelligence", to: "/predictions", icon: Award },
      { label: "Quant & Backtest Lab", to: "/quant", icon: Cpu },
      { label: "AI Research Assistant", to: "/assistant", icon: Bot },
    ],
  },
  {
    heading: "Trading & Portfolios",
    items: [
      { label: "Demo Trading (₹10L)", to: "/trading", icon: Briefcase },
      { label: "Portfolios & Risk", to: "/portfolios", icon: PieChart },
      { label: "Trading Journal", to: "/journal", icon: BookOpen },
      { label: "Smart Alerts", to: "/alerts", icon: Bell },
      { label: "Live Broker Gateway", to: "/broker", icon: ShieldCheck },
    ],
  },
  {
    heading: "Community & System",
    items: [
      { label: "Trader Forums", to: "/forums", icon: MessageSquare },
      { label: "Accounts & Isolation", to: "/accounts", icon: Wallet },
      { label: "System & Architecture", to: "/system", icon: Activity },
    ],
  },
];

const FLAT_NAV = NAV_GROUPS.flatMap((g) => g.items);

export function AppShell({
  children,
  backendHealthy,
  databaseConnected,
}: AppShellProps) {
  const navigate = useNavigate();
  const { user, accounts, activeAccount, switchingAccount, selectAccount, logout } =
    useAuth();
  const { theme, toggleTheme } = useTheme();
  const { notify } = useToast();
  const isDemo = activeAccount?.account_type !== "LIVE";

  const [collapsed, setCollapsed] = useState<boolean>(() => {
    return localStorage.getItem("stockvision_sidebar_collapsed") === "1";
  });

  const [globalQuery, setGlobalQuery] = useState("");
  const [globalHits, setGlobalHits] = useState<InstrumentSearchResult[]>([]);
  const [showSearchDrop, setShowSearchDrop] = useState(false);

  const [notifOpen, setNotifOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [profileOpen, setProfileOpen] = useState(false);

  const refreshInbox = async () => {
    try {
      const data = await fetchNotifications();
      setUnreadCount(data.unread_count);
      setNotifications(data.items);
    } catch {
      // ignore initial transient errors
    }
  };

  useEffect(() => {
    void refreshInbox();
    const timer = window.setInterval(() => {
      void refreshInbox();
    }, 30000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    const q = globalQuery.trim();
    if (!q) {
      setGlobalHits([]);
      return;
    }
    const t = window.setTimeout(() => {
      searchMarketInstruments(q)
        .then(setGlobalHits)
        .catch(() => setGlobalHits([]));
    }, 180);
    return () => window.clearTimeout(t);
  }, [globalQuery]);

  const toggleCollapsed = () => {
    setCollapsed((prev) => {
      const next = !prev;
      localStorage.setItem("stockvision_sidebar_collapsed", next ? "1" : "0");
      return next;
    });
  };

  const handleCheckAlerts = async () => {
    try {
      const res = await evaluateAlertsNow();
      await refreshInbox();
      if (res.triggered_count > 0) {
        notify(`${res.triggered_count} alert(s) triggered!`, "info");
      } else {
        notify(`Checked ${res.checked} active alert(s): no new triggers.`, "success");
      }
    } catch {
      notify("Failed to evaluate alerts.", "error");
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await markAllNotificationsRead();
      await refreshInbox();
    } catch {
      notify("Could not mark notifications read.", "error");
    }
  };

  return (
    <div className="min-h-screen bg-canvas text-slate-100 flex flex-col">
      {/* Top Terminal Bar: Isolation Mode + Global Search + Controls */}
      <header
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
            {isDemo ? "DEMO • PAPER" : "LIVE • BROKER"}
          </span>

          {activeAccount && (
            <span className="font-mono text-slate-200 tabular-nums">
              {formatMoney(activeAccount.cash_balance, activeAccount.currency)}
              {!isDemo &&
                ` • ${activeAccount.broker_connection?.status ?? "DISCONNECTED"}`}
            </span>
          )}

          {/* Global Instrument Quick Search */}
          <div className="relative hidden lg:block ml-2">
            <Search className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-2" />
            <input
              type="text"
              value={globalQuery}
              onFocus={() => setShowSearchDrop(true)}
              onBlur={() => window.setTimeout(() => setShowSearchDrop(false), 180)}
              onChange={(e) => {
                setGlobalQuery(e.target.value);
                setShowSearchDrop(true);
              }}
              placeholder="Jump to ticker (RELIANCE, NIFTY50, AAPL, BTC...)"
              className="w-72 rounded-lg bg-panel border border-borderSubtle pl-8 pr-3 py-1.5 text-xs text-white focus:outline-none focus:border-accentBlue"
            />
            {showSearchDrop && globalHits.length > 0 && (
              <div className="absolute left-0 right-0 mt-1 z-50 rounded-xl bg-panel border border-borderSubtle shadow-xl max-h-72 overflow-y-auto">
                {globalHits.slice(0, 10).map((item) => (
                  <button
                    key={`${item.exchange}-${item.symbol}`}
                    type="button"
                    onMouseDown={() => {
                      setGlobalQuery("");
                      setShowSearchDrop(false);
                      navigate(`/stocks/${item.exchange}/${item.symbol}`);
                    }}
                    className="w-full px-3 py-2 text-left hover:bg-elevated flex items-center justify-between border-b border-borderSubtle/50 last:border-b-0"
                  >
                    <div>
                      <div className="font-mono font-semibold text-white">
                        {item.symbol}
                      </div>
                      <div className="text-[11px] text-slate-400 truncate max-w-[180px]">
                        {item.name}
                      </div>
                    </div>
                    <span className="rounded bg-canvas px-1.5 py-0.5 text-[10px] font-mono text-accentCyan border border-borderSubtle">
                      {item.exchange}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {/* Account Mode Switcher */}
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

          {/* Theme Toggle */}
          <button
            type="button"
            onClick={toggleTheme}
            title={`Switch to ${theme === "dark" ? "Light" : "Dark"} Theme`}
            className="rounded-lg bg-panel border border-borderSubtle p-1.5 text-slate-300 hover:bg-elevated transition"
          >
            {theme === "dark" ? (
              <Sun className="h-3.5 w-3.5 text-accentAmber" />
            ) : (
              <Moon className="h-3.5 w-3.5 text-accentBlue" />
            )}
          </button>

          {/* Notification Centre Bell */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setNotifOpen((v) => !v)}
              title="Notification Centre"
              className="relative rounded-lg bg-panel border border-borderSubtle p-1.5 text-slate-300 hover:bg-elevated transition"
            >
              <Bell className="h-3.5 w-3.5" />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 h-4 min-w-[16px] px-1 rounded-full bg-accentRose text-white text-[10px] font-bold flex items-center justify-center">
                  {unreadCount}
                </span>
              )}
            </button>
            {notifOpen && (
              <div className="absolute right-0 mt-2 w-80 rounded-xl bg-panel border border-borderSubtle shadow-2xl z-50 p-3 space-y-2">
                <div className="flex items-center justify-between border-b border-borderSubtle pb-2">
                  <span className="font-semibold text-white">
                    Notifications ({unreadCount} unread)
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => void handleCheckAlerts()}
                      className="text-[11px] text-accentCyan hover:underline"
                    >
                      Check Alerts
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleMarkAllRead()}
                      className="text-[11px] text-slate-400 hover:text-white"
                    >
                      Mark Read
                    </button>
                  </div>
                </div>
                <div className="max-h-64 overflow-y-auto space-y-1.5">
                  {notifications.length === 0 ? (
                    <p className="text-slate-400 text-[11px] py-3 text-center">
                      No notifications yet. Configure triggers under Smart Alerts.
                    </p>
                  ) : (
                    notifications.slice(0, 12).map((n) => (
                      <div
                        key={n.id}
                        className={`rounded-lg border p-2 text-[11px] ${
                          n.is_read
                            ? "bg-canvas/50 border-borderSubtle/60 text-slate-400"
                            : "bg-accentBlue/10 border-accentBlue/30 text-slate-200"
                        }`}
                      >
                        <div className="font-semibold text-white">{n.title}</div>
                        <div className="mt-0.5">{n.message}</div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>

          {/* API / DB Telemetry */}
          <div className="hidden sm:flex items-center gap-2 font-mono text-[11px]">
            <span className="inline-flex items-center gap-1 text-slate-300">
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
            <span className="inline-flex items-center gap-1 text-slate-300">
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

          {/* Profile Menu */}
          {user && (
            <div className="relative pl-2 border-l border-borderSubtle">
              <button
                type="button"
                onClick={() => setProfileOpen((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-panel hover:bg-elevated border border-borderSubtle px-2.5 py-1 text-slate-200 transition"
              >
                <UserCircle2 className="h-3.5 w-3.5 text-accentCyan" />
                <span className="hidden md:inline max-w-[110px] truncate">
                  {user.full_name}
                </span>
              </button>
              {profileOpen && (
                <div className="absolute right-0 mt-2 w-56 rounded-xl bg-panel border border-borderSubtle shadow-xl z-50 p-3 space-y-2 text-xs">
                  <div className="border-b border-borderSubtle pb-2">
                    <div className="font-semibold text-white">{user.full_name}</div>
                    <div className="text-[11px] text-slate-400 truncate font-mono">
                      {user.email}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setProfileOpen(false);
                      navigate("/accounts");
                    }}
                    className="w-full text-left px-2 py-1.5 rounded hover:bg-elevated text-slate-200"
                  >
                    Accounts &amp; Isolation
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setProfileOpen(false);
                      navigate("/system");
                    }}
                    className="w-full text-left px-2 py-1.5 rounded hover:bg-elevated text-slate-200"
                  >
                    System Diagnostics
                  </button>
                  <button
                    type="button"
                    onClick={logout}
                    className="w-full text-left px-2 py-1.5 rounded hover:bg-accentRose/20 text-rose-300 flex items-center gap-1.5"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Sign Out
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </header>

      {/* Live Market Ticker Tape */}
      <LiveTickerTape />

      <div className="flex flex-1 min-h-0 flex-col md:flex-row">
        {/* Mobile Horizontal Navigation */}
        <nav className="flex md:hidden items-center gap-1.5 overflow-x-auto bg-panel border-b border-borderSubtle px-3 py-2">
          {FLAT_NAV.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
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

        {/* Collapsible Desktop Sidebar */}
        <aside
          className={`hidden md:flex flex-col bg-panel border-r border-borderSubtle transition-all duration-150 ${
            collapsed ? "w-16 p-2.5" : "w-64 p-3.5"
          }`}
        >
          <div className="mb-4 flex items-center justify-between gap-2">
            {!collapsed && (
              <div className="flex items-center gap-2.5">
                <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-accentBlue to-accentCyan flex items-center justify-center font-bold text-white shadow-sm shrink-0">
                  SV
                </div>
                <div>
                  <h1 className="text-xs font-semibold tracking-wide text-white">
                    STOCKVISION AI
                  </h1>
                  <p className="text-[10px] text-slate-400">
                    Quant Terminal v2.0
                  </p>
                </div>
              </div>
            )}
            <button
              type="button"
              onClick={toggleCollapsed}
              title={collapsed ? "Expand Sidebar" : "Collapse Sidebar"}
              className="rounded-lg bg-canvas border border-borderSubtle p-1.5 text-slate-400 hover:text-white mx-auto md:mx-0"
            >
              {collapsed ? (
                <ChevronRight className="h-3.5 w-3.5" />
              ) : (
                <ChevronLeft className="h-3.5 w-3.5" />
              )}
            </button>
          </div>

          <nav className="space-y-3 flex-1 overflow-y-auto pr-0.5">
            {NAV_GROUPS.map((group) => (
              <div key={group.heading} className="space-y-1">
                {!collapsed && (
                  <p className="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                    {group.heading}
                  </p>
                )}
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      title={collapsed ? item.label : undefined}
                      className={({ isActive }) =>
                        `flex items-center ${
                          collapsed ? "justify-center px-2" : "gap-2.5 px-2.5"
                        } rounded-lg py-1.5 text-xs font-medium transition ${
                          isActive
                            ? "bg-accentBlue/15 text-accentBlue border border-accentBlue/30"
                            : "text-slate-300 hover:bg-elevated/60"
                        }`
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      {!collapsed && (
                        <span className="truncate">{item.label}</span>
                      )}
                    </NavLink>
                  );
                })}
              </div>
            ))}
          </nav>

          {!collapsed && (
            <div className="mt-3 rounded-lg bg-elevated/60 border border-borderSubtle p-2.5 text-[10px] text-slate-400 leading-relaxed">
              <span className="font-semibold text-slate-200 block">
                Data Provenance Guarantee
              </span>
              Verified Yahoo/RSS market data &amp; delayed feed disclosures. Zero
              fabricated prices.
            </div>
          )}
        </aside>

        {/* Main Workspace */}
        <main className="flex-1 p-4 md:p-6 overflow-y-auto min-w-0">
          {children}
        </main>
      </div>
    </div>
  );
}
