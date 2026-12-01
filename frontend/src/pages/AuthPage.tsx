import { useState, type FormEvent } from "react";
import axios from "axios";
import { LockKeyhole, ShieldCheck, Wallet } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export function AuthPage() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [currency, setCurrency] = useState<"INR" | "USD">("INR");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register({
          email,
          full_name: fullName,
          password,
          preferred_currency: currency,
        });
      }
    } catch (err) {
      if (axios.isAxiosError(err)) {
        const detail = err.response?.data?.detail;
        setError(
          typeof detail === "string"
            ? detail
            : "Authentication failed. Please verify your inputs."
        );
      } else {
        setError("Unexpected authentication error.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-canvas text-slate-100 flex items-center justify-center p-4">
      <div className="w-full max-w-4xl grid grid-cols-1 md:grid-cols-2 gap-6 items-stretch">
        {/* Left Info Panel */}
        <div className="rounded-2xl bg-panel border border-borderSubtle p-7 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-3 mb-6">
              <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-accentBlue to-accentCyan flex items-center justify-center font-bold text-white">
                SV
              </div>
              <div>
                <h1 className="text-lg font-semibold tracking-wide text-white">
                  STOCKVISION AI
                </h1>
                <p className="text-xs text-slate-400">
                  Financial Visualization &amp; AI Forecasting Terminal
                </p>
              </div>
            </div>

            <h2 className="text-xl font-semibold text-white leading-snug">
              Institutional-grade separation between Paper &amp; Live capital.
            </h2>
            <p className="text-sm text-slate-400 mt-3 leading-relaxed">
              Sign in or create an account to access your isolated trading
              workspace. Every new user receives an independent virtual ledger
              and a separate live broker slot.
            </p>
          </div>

          <div className="space-y-3 mt-8">
            <div className="rounded-xl bg-elevated/60 border border-borderSubtle p-3.5 flex items-start gap-3">
              <Wallet className="h-4 w-4 text-accentBlue shrink-0 mt-0.5" />
              <div className="text-xs">
                <p className="font-semibold text-slate-200">
                  ₹10,00,000 Virtual Demo Account
                </p>
                <p className="text-slate-400 mt-0.5">
                  Auto-provisioned on registration with an immutable opening
                  ledger transaction.
                </p>
              </div>
            </div>
            <div className="rounded-xl bg-elevated/60 border border-borderSubtle p-3.5 flex items-start gap-3">
              <ShieldCheck className="h-4 w-4 text-accentEmerald shrink-0 mt-0.5" />
              <div className="text-xs">
                <p className="font-semibold text-slate-200">
                  Strict DEMO vs. LIVE Isolation
                </p>
                <p className="text-slate-400 mt-0.5">
                  Separate account rows, risk rules, and server-side routing
                  prevent cross-contamination.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Right Form Panel */}
        <div className="rounded-2xl bg-panel border border-borderSubtle p-7">
          <div className="flex rounded-lg bg-elevated p-1 mb-6">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError(null);
              }}
              className={`flex-1 rounded-md py-2 text-xs font-medium transition ${
                mode === "login"
                  ? "bg-accentBlue text-white shadow"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError(null);
              }}
              className={`flex-1 rounded-md py-2 text-xs font-medium transition ${
                mode === "register"
                  ? "bg-accentBlue text-white shadow"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Create Account
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Full Name
                </label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Aarav Mehta"
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-accentBlue"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Email Address
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@domain.com"
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-accentBlue"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Password
              </label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-accentBlue"
              />
            </div>

            {mode === "register" && (
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Preferred Display Currency
                </label>
                <select
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value as "INR" | "USD")}
                  className="w-full rounded-lg bg-canvas border border-borderSubtle px-3.5 py-2.5 text-sm text-white focus:outline-none focus:border-accentBlue"
                >
                  <option value="INR">INR (₹ — Indian Markets)</option>
                  <option value="USD">USD ($ — International Markets)</option>
                </select>
              </div>
            )}

            {error && (
              <div className="rounded-lg bg-accentRose/15 border border-accentRose/30 px-3.5 py-2.5 text-xs text-rose-200">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-accentBlue hover:bg-blue-600 px-4 py-2.5 text-sm font-medium text-white transition disabled:opacity-60"
            >
              <LockKeyhole className="h-4 w-4" />
              {submitting
                ? "Authenticating..."
                : mode === "login"
                  ? "Sign In to Terminal"
                  : "Create Account & Provision ₹10L Demo"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
