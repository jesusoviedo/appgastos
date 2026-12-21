import { createContext, type ReactNode, useCallback, useContext, useEffect, useRef, useState } from "react";

export interface ToastOptions {
  type?: "info" | "error" | "warning";
  text: string;
  /** Si está, se muestra el botón "Deshacer". */
  undo?: () => Promise<unknown>;
}

interface Toast extends ToastOptions {
  id: number;
}

const ToastContext = createContext<(options: ToastOptions) => void>(() => undefined);

export function useToast() {
  return useContext(ToastContext);
}

function ToastItem({ toast, onClose }: { toast: Toast; onClose: (id: number) => void }) {
  const notify = useToast();
  const duration = toast.undo || toast.type === "error" || toast.type === "warning" ? 8000 : 4000;

  useEffect(() => {
    const timer = window.setTimeout(() => onClose(toast.id), duration);
    return () => window.clearTimeout(timer);
  }, [toast.id, duration, onClose]);

  async function undo() {
    onClose(toast.id);
    try {
      await toast.undo?.();
    } catch (err) {
      notify({ type: "error", text: `No se pudo deshacer: ${(err as Error).message}` });
    }
  }

  return (
    <div className={`toast ${toast.type ?? "info"}`} role={toast.type === "error" || toast.type === "warning" ? "alert" : "status"}>
      <span>{toast.text}</span>
      {toast.undo && (
        <button type="button" className="toast-undo" onClick={undo}>Deshacer</button>
      )}
      <button type="button" className="toast-close" aria-label="Cerrar aviso" onClick={() => onClose(toast.id)}>
        ×
      </button>
    </div>
  );
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(0);
  const notify = useCallback((options: ToastOptions) => {
    nextId.current += 1;
    const id = nextId.current;
    setToasts((current) => [...current, { ...options, id }]);
  }, []);
  const close = useCallback((id: number) => setToasts((current) => current.filter((t) => t.id !== id)), []);

  return (
    <ToastContext.Provider value={notify}>
      {children}
      <div className="toasts">
        {toasts.map((toast) => (
          <ToastItem key={toast.id} toast={toast} onClose={close} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}
