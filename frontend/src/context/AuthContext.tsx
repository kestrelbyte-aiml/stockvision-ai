import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import {
  AUTH_TOKEN_STORAGE_KEY,
  AUTH_UNAUTHORIZED_EVENT,
  fetchCurrentSession,
  loginUser,
  registerUser,
  switchActiveAccount,
} from "../services/api";
import type { AuthSession, TradingAccount, UserProfile } from "../types/auth";

interface AuthContextValue {
  user: UserProfile | null;
  accounts: TradingAccount[];
  activeAccount: TradingAccount | null;
  isAuthenticated: boolean;
  initializing: boolean;
  switchingAccount: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    preferred_currency: "INR" | "USD";
  }) => Promise<void>;
  logout: () => void;
  selectAccount: (accountId: string) => Promise<void>;
  refreshSession: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [accounts, setAccounts] = useState<TradingAccount[]>([]);
  const [activeAccount, setActiveAccount] = useState<TradingAccount | null>(null);
  const [initializing, setInitializing] = useState<boolean>(true);
  const [switchingAccount, setSwitchingAccount] = useState<boolean>(false);

  const applySession = useCallback((session: AuthSession) => {
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, session.access_token);
    setUser(session.user);
    setAccounts(session.accounts);
    setActiveAccount(session.active_account);
  }, []);

  const clearSession = useCallback(() => {
    localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
    setUser(null);
    setAccounts([]);
    setActiveAccount(null);
  }, []);

  useEffect(() => {
    const handleUnauthorized = () => clearSession();
    window.addEventListener(AUTH_UNAUTHORIZED_EVENT, handleUnauthorized);
    return () =>
      window.removeEventListener(AUTH_UNAUTHORIZED_EVENT, handleUnauthorized);
  }, [clearSession]);

  useEffect(() => {
    const token = localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
    if (!token) {
      setInitializing(false);
      return;
    }
    fetchCurrentSession()
      .then(applySession)
      .catch(() => clearSession())
      .finally(() => setInitializing(false));
  }, [applySession, clearSession]);

  const login = useCallback(
    async (email: string, password: string) => {
      const session = await loginUser({ email, password });
      applySession(session);
    },
    [applySession]
  );

  const register = useCallback(
    async (payload: {
      email: string;
      full_name: string;
      password: string;
      preferred_currency: "INR" | "USD";
    }) => {
      const session = await registerUser(payload);
      applySession(session);
    },
    [applySession]
  );

  const logout = useCallback(() => {
    clearSession();
  }, [clearSession]);

  const selectAccount = useCallback(async (accountId: string) => {
    setSwitchingAccount(true);
    try {
      const res = await switchActiveAccount(accountId);
      setActiveAccount(res.active_account);
      setAccounts((prev) =>
        prev.map((acc) => ({
          ...acc,
          is_selected: acc.id === res.active_account.id,
        }))
      );
      setUser((prev) =>
        prev ? { ...prev, active_account_id: res.active_account.id } : prev
      );
    } finally {
      setSwitchingAccount(false);
    }
  }, []);

  const refreshSession = useCallback(async () => {
    const session = await fetchCurrentSession();
    applySession(session);
  }, [applySession]);

  return (
    <AuthContext.Provider
      value={{
        user,
        accounts,
        activeAccount,
        isAuthenticated: user !== null,
        initializing,
        switchingAccount,
        login,
        register,
        logout,
        selectAccount,
        refreshSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}
