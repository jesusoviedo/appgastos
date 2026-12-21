import { useState } from "react";
import { exportUrl } from "../api";
import { useFormat } from "../format";
import Dialog from "./Dialog";

interface Props {
  kind: "expenses" | "incomes";
  /** Mes que se está viendo (YYYY-MM), para el rango inicial. */
  month: string;
  onClose: () => void;
}

function lastDay(month: string): string {
  const [year, number] = month.split("-").map(Number);
  return `${month}-${String(new Date(year, number, 0).getDate()).padStart(2, "0")}`;
}

/** Elige el rango de fechas y descarga el CSV. */
export default function ExportDialog({ kind, month, onClose }: Props) {
  const fmt = useFormat();
  const [start, setStart] = useState(`${month}-01`);
  const [end, setEnd] = useState(lastDay(month));
  const year = month.slice(0, 4);
  const invalid = Boolean(start && end && start > end);
  const label = kind === "expenses" ? "gastos" : "ingresos";

  return (
    <Dialog title={`Exportar ${label} a CSV`} onClose={onClose}>
      <div className="quick">
        <button type="button" className="ghost" onClick={() => (setStart(`${month}-01`), setEnd(lastDay(month)))}>
          {fmt.month(month)}
        </button>
        <button type="button" className="ghost" onClick={() => (setStart(`${year}-01-01`), setEnd(`${year}-12-31`))}>
          Año {year}
        </button>
        <button type="button" className="ghost" onClick={() => (setStart(""), setEnd(""))}>
          Todo
        </button>
      </div>
      <div className="form-grid">
        <label>
          Desde
          <input type="date" value={start} onChange={(e) => setStart(e.target.value)} />
        </label>
        <label>
          Hasta
          <input type="date" value={end} onChange={(e) => setEnd(e.target.value)} />
        </label>
      </div>
      <p className="muted">
        El archivo se abre directo en Excel o LibreOffice (separado por punto y coma, con tildes).
        Dejá una fecha vacía para no limitar ese extremo.
      </p>
      {invalid && <div className="alert error">La fecha inicial es posterior a la final.</div>}
      <div className="dialog-actions">
        <button type="button" className="ghost" onClick={onClose}>Cancelar</button>
        {invalid ? (
          <button type="button" disabled>Descargar CSV</button>
        ) : (
          <a
            className="button"
            href={exportUrl(kind, start || undefined, end || undefined)}
            download
            onClick={() => void window.setTimeout(onClose, 200)}
          >
            Descargar CSV
          </a>
        )}
      </div>
    </Dialog>
  );
}
