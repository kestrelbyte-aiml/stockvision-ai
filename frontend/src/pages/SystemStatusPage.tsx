import {
  CheckCircle2,
  Clock,
  Database,
  RefreshCw,
  Server,
  ShieldAlert,
} from "lucide-react";
import type { HealthResponse, SystemInfoResponse } from "../types/system";

interface SystemStatusPageProps {
  health: HealthResponse | null;
  systemInfo: SystemInfoResponse | null;
  loading: boolean;
  error: string | null;
  onRefresh: () => void;
}

export function SystemStatusPage({
  health,
  systemInfo,
  loading,
  error,
  onRefresh,
}: SystemStatusPageProps) {
  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-white">
            Core Infrastructure Status
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Phase 1 verifies FastAPI connectivity, PostgreSQL/SQLite schema
            readiness, and frontend-to-backend communication.
          </p>
        </div>

        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg bg-elevated hover:bg-slate-800 border border-borderSubtle px-3.5 py-2 text-xs font-medium text-slate-200 transition disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh Telemetry
        </button>
      </div>

      {error && (
        <div className="rounded-xl bg-accentRose/10 border border-accentRose/30 p-4 flex items-start gap-3 text-sm text-rose-200">
          <ShieldAlert className="h-5 w-5 text-accentRose shrink-0 mt-0.5" />
          <div>
            <p className="font-medium">Backend API unreachable</p>
            <p className="text-xs text-rose-300/90 mt-1">
              {error} — Start the FastAPI server on port 8000 to verify live
              telemetry.
            </p>
          </div>
        </div>
      )}

      {/* Telemetry Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="rounded-xl bg-panel border border-borderSubtle p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>FastAPI Service</span>
            <Server className="h-4 w-4 text-accentBlue" />
          </div>
          <p className="text-lg font-semibold text-white mt-2">
            {health ? health.status.toUpperCase() : "WAITING"}
          </p>
          <p className="text-xs text-slate-400 font-mono mt-1">
            {health ? `v${health.version} (${health.environment})` : "No signal"}
          </p>
        </div>

        <div className="rounded-xl bg-panel border border-borderSubtle p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Relational Database</span>
            <Database className="h-4 w-4 text-accentCyan" />
          </div>
          <p className="text-lg font-semibold text-white mt-2">
            {health?.database_connected ? "CONNECTED" : "DISCONNECTED"}
          </p>
          <p className="text-xs text-slate-400 font-mono mt-1">
            Dialect: {health?.database_backend ?? "unknown"}
          </p>
        </div>

        <div className="rounded-xl bg-panel border border-borderSubtle p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Supported Scope</span>
            <CheckCircle2 className="h-4 w-4 text-accentEmerald" />
          </div>
          <p className="text-lg font-semibold text-white mt-2 tabular-nums">
            {systemInfo
              ? `${systemInfo.supported_markets.length} Exchanges • ${systemInfo.planned_models.length} ML Models`
              : "Loading..."}
          </p>
          <p className="text-xs text-slate-400 mt-1">
            {systemInfo
              ? systemInfo.supported_markets.join(" / ")
              : "NSE / BSE / NASDAQ / NYSE"}
          </p>
        </div>
      </div>

      {/* Policy & Roadmap */}
      <div className="rounded-xl bg-panel border border-borderSubtle p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-white">
            Development Roadmap Progress
          </h3>
          {systemInfo && (
            <span className="text-[11px] font-mono text-accentCyan bg-accentCyan/10 border border-accentCyan/20 rounded-md px-2.5 py-1">
              {systemInfo.data_integrity_policy}
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {(systemInfo?.phases ?? []).map((phase) => {
            const isDone = phase.status === "completed";
            return (
              <div
                key={phase.phase}
                className={`rounded-lg border px-3.5 py-3 flex items-center justify-between text-xs ${
                  isDone
                    ? "bg-accentEmerald/10 border-accentEmerald/30 text-emerald-100"
                    : "bg-elevated/40 border-borderSubtle text-slate-300"
                }`}
              >
                <span className="font-medium">
                  Phase {phase.phase}: {phase.name}
                </span>
                <span className="inline-flex items-center gap-1 font-mono text-[11px]">
                  {isDone ? (
                    <>
                      <CheckCircle2 className="h-3.5 w-3.5 text-accentEmerald" />
                      DONE
                    </>
                  ) : (
                    <>
                      <Clock className="h-3.5 w-3.5 text-slate-500" />
                      PENDING
                    </>
                  )}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
