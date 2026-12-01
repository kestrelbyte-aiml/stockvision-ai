import { useEffect, useState } from "react";
import {
  ArrowLeftRight,
  CheckCircle2,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Wallet,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { fetchAccountLedger } from "../services/api";
import type { LedgerTransaction } from "../types/auth";
import { formatMoney } from "../utils/format";

export function AccountOverviewPage() {
  const { user, accounts, activeAccount, switchingAccount, selectAccount } =
    useAuth();
  const [ledger, setLedger] = useState<LedgerTransaction[]>([]);
  const [loadingLedger, setLoadingLedger] = useState(false);

  useEffect(() => {
    if (!activeAccount) {
      setLedger([]);
      return;
    }
    setLoadingLedger(true);
    fetchAccountLedger(activeAccount.id)
      .then(setLedger)
      .catch(() => setLedger([]))
      .finally(() => setLoadingLedger(false));
  }, [activeAccount]);

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight text-white">
          Account Isolation &amp; Virtual Ledger
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Signed in as <span className="text-slate-200">{user?.full_name}</span>{" "}
          (<span className="font-mono text-xs">{user?.email}</span>). Demo
          paper funds and Live broker credentials remain strictly isolated.
        </p>
      </div>

      {/* Side-by-Side Isolated Accounts */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {accounts.map((account) => {
          const isDemo = account.account_type === "DEMO";
          const isSelected = activeAccount?.id === account.id;
          return (
            <div
              key={account.id}
              className={`rounded-xl border p-5 transition ${
                isSelected
                  ? isDemo
                    ? "bg-accentBlue/10 border-accentBlue/50"
                    : "bg-accentRose/10 border-accentRose/50"
                  : "bg-panel border-borderSubtle"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                      isDemo
                        ? "bg-accentBlue/20 text-accentBlue"
                        : "bg-accentRose/20 text-accentRose"
                    }`}
                  >
                    {isDemo ? (
                      <Wallet className="h-3 w-3" />
                    ) : (
                      <ShieldAlert className="h-3 w-3" />
                    )}
                    {account.account_type} ACCOUNT
                  </span>
                  <h3 className="text-base font-semibold text-white mt-2">
                    {account.label}
                  </h3>
                  <p className="text-xs text-slate-400 font-mono">
                    Provider: {account.broker_name}
                    {account.broker_connection
                      ? ` • ${account.broker_connection.status}`
                      : ""}
                  </p>
                </div>

                <button
                  type="button"
                  disabled={isSelected || switchingAccount}
                  onClick={() => void selectAccount(account.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    isSelected
                      ? "bg-accentEmerald/20 text-accentEmerald border border-accentEmerald/30 cursor-default"
                      : "bg-elevated hover:bg-slate-800 text-slate-200 border border-borderSubtle"
                  }`}
                >
                  {isSelected ? (
                    <>
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Active
                    </>
                  ) : (
                    <>
                      <ArrowLeftRight className="h-3.5 w-3.5" />
                      Switch Here
                    </>
                  )}
                </button>
              </div>

              <div className="mt-5 pt-4 border-t border-borderSubtle/70 flex items-end justify-between">
                <div>
                  <p className="text-[11px] uppercase tracking-wider text-slate-400">
                    Available Cash Balance
                  </p>
                  <p className="text-2xl font-semibold text-white tabular-nums mt-0.5">
                    {formatMoney(account.cash_balance, account.currency)}
                  </p>
                </div>

                {account.risk_rule && (
                  <div className="text-right text-[11px] text-slate-400 font-mono">
                    <p>Max Pos: {account.risk_rule.max_position_pct}%</p>
                    <p>
                      Stop-Loss:{" "}
                      {account.risk_rule.require_stop_loss
                        ? "Required"
                        : "Optional"}
                    </p>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Risk & Isolation Policy Banner */}
      {activeAccount?.risk_rule && (
        <div className="rounded-xl bg-panel border border-borderSubtle p-4 flex flex-wrap items-center justify-between gap-4 text-xs">
          <div className="flex items-center gap-2.5 text-slate-200">
            {activeAccount.account_type === "DEMO" ? (
              <ShieldCheck className="h-4 w-4 text-accentBlue" />
            ) : (
              <Lock className="h-4 w-4 text-accentRose" />
            )}
            <span>
              Active Risk Guardrails ({activeAccount.account_type}): Max{" "}
              <strong className="font-mono">
                {activeAccount.risk_rule.max_position_pct}%
              </strong>{" "}
              per position • Daily loss cap{" "}
              <strong className="font-mono">
                {formatMoney(
                  activeAccount.risk_rule.max_daily_loss,
                  activeAccount.currency
                )}
              </strong>{" "}
              • Max open orders{" "}
              <strong className="font-mono">
                {activeAccount.risk_rule.max_open_orders}
              </strong>
            </span>
          </div>
          <span className="font-mono text-[11px] text-slate-400">
            Kill Switch:{" "}
            {activeAccount.risk_rule.kill_switch_active ? "ENGAGED" : "READY"}
          </span>
        </div>
      )}

      {/* Ledger Audit Log */}
      <div className="rounded-xl bg-panel border border-borderSubtle overflow-hidden">
        <div className="px-5 py-4 border-b border-borderSubtle flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-white">
              Immutable Cash Ledger ({activeAccount?.account_type ?? "—"})
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Every balance change is recorded separately per account ID.
            </p>
          </div>
          <span className="text-xs font-mono text-slate-400">
            {ledger.length} entries
          </span>
        </div>

        {loadingLedger ? (
          <div className="p-6 text-xs text-slate-400">Loading ledger...</div>
        ) : ledger.length === 0 ? (
          <div className="p-6 text-xs text-slate-400">
            No ledger transactions recorded on this account yet.
            {activeAccount?.account_type === "LIVE" &&
              " Connect a real broker in Phase 7 to sync live capital."}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-elevated/60 text-slate-400 uppercase tracking-wider text-[11px]">
                <tr>
                  <th className="px-5 py-3">Entry Type</th>
                  <th className="px-5 py-3">Description</th>
                  <th className="px-5 py-3 text-right">Amount</th>
                  <th className="px-5 py-3 text-right">Balance After</th>
                  <th className="px-5 py-3 text-right">Timestamp (UTC)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle">
                {ledger.map((tx) => (
                  <tr key={tx.id} className="hover:bg-elevated/30">
                    <td className="px-5 py-3 font-mono text-accentEmerald">
                      {tx.entry_type}
                    </td>
                    <td className="px-5 py-3 text-slate-300">
                      {tx.description ?? "—"}
                    </td>
                    <td className="px-5 py-3 text-right font-mono tabular-nums text-emerald-300">
                      +{formatMoney(tx.amount, activeAccount?.currency ?? "INR")}
                    </td>
                    <td className="px-5 py-3 text-right font-mono tabular-nums text-white">
                      {formatMoney(
                        tx.balance_after,
                        activeAccount?.currency ?? "INR"
                      )}
                    </td>
                    <td className="px-5 py-3 text-right font-mono text-slate-400">
                      {new Date(tx.created_at).toISOString().replace("T", " ").slice(0, 19)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
