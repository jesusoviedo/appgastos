import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { useSearchParams } from "react-router-dom";

const DATA_CHANGED = "appgastos:data-changed";

/** Avisa a las cargas activas que hubo cambios, aunque vengan de otra pantalla ("Deshacer"). */
export function notifyDataChanged() {
  window.dispatchEvent(new Event(DATA_CHANGED));
}

/** Ejecuta una carga asíncrona y expone datos, error y una función para recargar. */
export function useAsync<T>(loader: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    loader()
      .then((result) => {
        if (active) {
          setData(result);
          setError(null);
        }
      })
      .catch((err: unknown) => active && setError(err instanceof Error ? err.message : String(err)))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [...deps, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    window.addEventListener(DATA_CHANGED, reload);
    return () => window.removeEventListener(DATA_CHANGED, reload);
  }, [reload]);

  return { data, error, loading, reload };
}

/** Parámetros de la URL, con una actualización que conserva los que no se tocan. */
export function useUrlParams() {
  const [params, setParams] = useSearchParams();

  function update(patch: Record<string, string>, options?: { replace?: boolean }) {
    setParams((previous) => {
      const next = new URLSearchParams(previous);
      for (const [key, value] of Object.entries(patch)) {
        if (value) next.set(key, value);
        else next.delete(key);
      }
      return next;
    }, options);
  }

  return [params, update] as const;
}

export type SortDir = "asc" | "desc";

/** Orden de una tabla, guardado en la URL (`orden` y `dir`). */
export function useSort<K extends string>(keys: readonly K[], defaultKey: K) {
  const [params, update] = useUrlParams();
  const requested = params.get("orden") as K;
  const key = keys.includes(requested) ? requested : defaultKey;
  const requestedDir = params.get("dir");
  // Las fechas y los montos arrancan de mayor a menor; los textos, de la A a la Z.
  const initialDir = (k: K): SortDir => (k === "fecha" || k === "monto" ? "desc" : "asc");
  const dir: SortDir = requestedDir === "asc" || requestedDir === "desc" ? requestedDir : initialDir(key);

  function toggle(next: K) {
    const nextDir = next === key ? (dir === "asc" ? "desc" : "asc") : initialDir(next);
    update({ orden: next, dir: nextDir }, { replace: true });
  }

  return { key, dir, toggle };
}

const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");

/** Si el sistema está en modo oscuro (se actualiza solo). */
export function useDarkMode(): boolean {
  return useSyncExternalStore(
    (onChange) => {
      darkQuery.addEventListener("change", onChange);
      return () => darkQuery.removeEventListener("change", onChange);
    },
    () => darkQuery.matches,
  );
}
