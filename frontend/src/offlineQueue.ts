/** Cola de movimientos cargados sin conexión: se guardan en este dispositivo y se envían al volver la red. */
import { useEffect, useSyncExternalStore } from "react";
import { api, ApiError, NetworkError } from "./api";
import { notifyDataChanged } from "./hooks";
import type { ExpenseInput, IncomeInput } from "./types";

const KEY = "appgastos:offline-queue";
const CHANGED = "appgastos:queue-changed";

export interface QueuedEntry {
  id: string;
  kind: "expense" | "income";
  payload: ExpenseInput | IncomeInput;
  queuedAt: string;
  /** Motivo por el que el servidor lo rechazó; no se reintenta solo. */
  error?: string;
}

function read(): QueuedEntry[] {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "[]") as QueuedEntry[];
  } catch {
    return [];
  }
}

function write(entries: QueuedEntry[]) {
  localStorage.setItem(KEY, JSON.stringify(entries));
  window.dispatchEvent(new Event(CHANGED));
}

/** `id` es la clave de idempotencia: la misma con la que se intentó enviar, para no duplicar si el servidor sí lo guardó. */
export function enqueue(kind: QueuedEntry["kind"], payload: QueuedEntry["payload"], id = crypto.randomUUID()) {
  write([...read(), { id, kind, payload, queuedAt: new Date().toISOString() }]);
}

export function discard(id: string) {
  write(read().filter((entry) => entry.id !== id));
}

/** Vuelve a intentar uno que el servidor había rechazado. */
export function retry(id: string) {
  write(read().map((entry) => (entry.id === id ? { ...entry, error: undefined } : entry)));
}

function subscribe(onChange: () => void) {
  window.addEventListener("storage", onChange);
  window.addEventListener(CHANGED, onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(CHANGED, onChange);
  };
}

export function useQueue(): QueuedEntry[] {
  const raw = useSyncExternalStore(subscribe, () => localStorage.getItem(KEY) ?? "[]");
  return JSON.parse(raw) as QueuedEntry[];
}

let flushing = false;

/** Envía de a uno, en orden. Se detiene al primer corte de red o sesión vencida. */
export async function flushQueue(): Promise<{ sent: number; failed: number }> {
  const result = { sent: 0, failed: 0 };
  if (flushing) return result;
  flushing = true;
  try {
    for (const entry of read().filter((e) => !e.error)) {
      try {
        if (entry.kind === "expense") await api.createExpense(entry.payload as ExpenseInput, entry.id);
        else await api.createIncome(entry.payload as IncomeInput, entry.id);
        discard(entry.id);
        result.sent++;
      } catch (err) {
        if (err instanceof NetworkError || (err instanceof ApiError && err.status === 401)) break;
        write(read().map((e) => (e.id === entry.id ? { ...e, error: (err as Error).message } : e)));
        result.failed++;
      }
    }
  } finally {
    flushing = false;
  }
  if (result.sent > 0) notifyDataChanged();
  return result;
}

function subscribeOnline(onChange: () => void) {
  window.addEventListener("online", onChange);
  window.addEventListener("offline", onChange);
  return () => {
    window.removeEventListener("online", onChange);
    window.removeEventListener("offline", onChange);
  };
}

export function useOnline(): boolean {
  return useSyncExternalStore(subscribeOnline, () => navigator.onLine);
}

/** Envía la cola al abrir la app, al volver la red y cada tanto mientras haya algo pendiente. */
export function useQueueSync(onResult: (result: { sent: number; failed: number }) => void) {
  const online = useOnline();
  const pending = useQueue().filter((entry) => !entry.error).length;

  useEffect(() => {
    if (!online || pending === 0) return;
    const run = () => flushQueue().then((result) => (result.sent || result.failed) && onResult(result));
    run();
    const timer = window.setInterval(run, 30000);
    return () => window.clearInterval(timer);
  }, [online, pending > 0]);
}
