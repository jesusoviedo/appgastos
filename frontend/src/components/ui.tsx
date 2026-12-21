import { type ReactNode, useEffect, useRef, useState } from "react";
import { shiftMonth, useFormat } from "../format";
import type { SortDir } from "../hooks";

export function Delta({
  value,
  inverse = false,
  label,
}: {
  value: number | null | undefined;
  /** Para gastos, subir es malo: se muestra en rojo. */
  inverse?: boolean;
  label?: string;
}) {
  const fmt = useFormat();
  if (value === null || value === undefined) return <span className="delta neutral">— {label}</span>;
  const good = inverse ? value < 0 : value > 0;
  const cls = value === 0 ? "neutral" : good ? "good" : "bad";
  const arrow = value > 0 ? "▲" : value < 0 ? "▼" : "•";
  return (
    <span className={`delta ${cls}`}>
      {arrow} {fmt.pct(value)} {label}
    </span>
  );
}

export function Kpi({ title, value, children }: { title: string; value: string; children?: ReactNode }) {
  return (
    <div className="card kpi">
      <div className="kpi-title">{title}</div>
      <div className="kpi-value">{value}</div>
      {children && <div className="kpi-extra">{children}</div>}
    </div>
  );
}

export function MonthPicker({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const fmt = useFormat();
  return (
    <div className="month-picker">
      <button type="button" className="ghost" onClick={() => onChange(shiftMonth(value, -1))} aria-label="Mes anterior">
        ‹
      </button>
      <input type="month" value={value} onChange={(e) => e.target.value && onChange(e.target.value)} />
      <span className="month-label">{fmt.month(value)}</span>
      <button type="button" className="ghost" onClick={() => onChange(shiftMonth(value, 1))} aria-label="Mes siguiente">
        ›
      </button>
    </div>
  );
}

export function Status({ loading, error }: { loading: boolean; error: string | null }) {
  if (error) return <div className="alert error">No se pudo cargar: {error}</div>;
  if (loading) return <div className="muted">Cargando…</div>;
  return null;
}

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="page-header">
      <h1>{title}</h1>
      <div className="page-actions">{children}</div>
    </header>
  );
}

export function EmptyState({ message, children }: { message: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <p className="muted">{message}</p>
      {children && <div className="empty-actions">{children}</div>}
    </div>
  );
}

export function SortableTh<K extends string>({
  column,
  sort,
  className,
  children,
}: {
  column: K;
  sort: { key: K; dir: SortDir; toggle: (key: K) => void };
  className?: string;
  children: ReactNode;
}) {
  const active = sort.key === column;
  return (
    <th className={className} aria-sort={active ? (sort.dir === "asc" ? "ascending" : "descending") : undefined}>
      <button type="button" className="sort" onClick={() => sort.toggle(column)}>
        {children} <span aria-hidden="true">{active ? (sort.dir === "asc" ? "▲" : "▼") : "↕"}</span>
      </button>
    </th>
  );
}

/** Campo de búsqueda. Guarda su propio texto para no perder el cursor mientras cambia la URL. */
export function SearchInput({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const [text, setText] = useState(value);
  const input = useRef<HTMLInputElement>(null);

  // La URL llega con retraso respecto del teclado: con el foco puesto, manda lo que se escribe.
  useEffect(() => {
    if (document.activeElement !== input.current) setText(value);
  }, [value]);

  return (
    <input
      ref={input}
      type="search"
      aria-label="Buscar por descripción"
      placeholder="Buscar por descripción…"
      value={text}
      onChange={(event) => {
        setText(event.target.value);
        onChange(event.target.value);
      }}
    />
  );
}
