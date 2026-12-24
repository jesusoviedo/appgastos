import { createContext, type FormEvent, type ReactNode, useContext, useEffect, useRef, useState } from "react";
import { api, ApiError, UNAUTHORIZED_EVENT } from "../api";
import type { SessionInfo } from "../types";

interface AuthState {
  /** Si la instalación pide contraseña. */
  required: boolean;
  username: string | null;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState>({ required: false, username: null, logout: async () => undefined });

export function useAuth() {
  return useContext(AuthContext);
}

function Login({ onLogin }: { onLogin: (info: SessionInfo) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const passwordRef = useRef<HTMLInputElement>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onLogin(await api.login(username, password));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo conectar con el servidor.");
      setPassword("");
      passwordRef.current?.focus();
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login">
      <form className="card login-card" onSubmit={submit}>
        <img className="login-logo" src="/favicon.svg" alt="" width={56} height={56} />
        <h1>Pirapire</h1>
        <p className="muted">Iniciá sesión para continuar.</p>
        <label>
          Usuario
          <input autoFocus required autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} />
        </label>
        <label>
          Contraseña
          <input
            ref={passwordRef}
            required
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        {error && <div className="alert error" role="alert">{error}</div>}
        <button type="submit" disabled={busy}>{busy ? "Entrando…" : "Entrar"}</button>
      </form>
    </main>
  );
}

/** Muestra el inicio de sesión cuando hace falta y la aplicación cuando ya hay sesión. */
export function AuthGate({ children }: { children: ReactNode }) {
  const [info, setInfo] = useState<SessionInfo | null>(null);
  const [needsLogin, setNeedsLogin] = useState(false);
  const [ready, setReady] = useState(false);
  // Cambia al entrar, para que las pantallas vuelvan a cargar sus datos con la sesión nueva.
  const [session, setSession] = useState(0);

  useEffect(() => {
    api
      .me()
      .then((current) => {
        setInfo(current);
        setNeedsLogin(current.auth_required && !current.authenticated);
      })
      // Sin red: se deja abrir la app para poder cargar movimientos sin conexión.
      .catch(() => undefined)
      .finally(() => setReady(true));
  }, []);

  useEffect(() => {
    const expired = () => setNeedsLogin(true);
    window.addEventListener(UNAUTHORIZED_EVENT, expired);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, expired);
  }, []);

  if (!ready) return null;
  if (needsLogin) {
    return (
      <Login
        onLogin={(current) => {
          setInfo(current);
          setNeedsLogin(false);
          setSession((n) => n + 1);
        }}
      />
    );
  }

  const state: AuthState = {
    required: info?.auth_required ?? false,
    username: info?.username ?? null,
    async logout() {
      await api.logout().catch(() => undefined);
      // El navegador guarda copias de las últimas respuestas para uso sin conexión: se borran.
      navigator.serviceWorker?.controller?.postMessage({ type: "clear-api" });
      setNeedsLogin(true);
    },
  };
  return <AuthContext.Provider value={state} key={session}>{children}</AuthContext.Provider>;
}
