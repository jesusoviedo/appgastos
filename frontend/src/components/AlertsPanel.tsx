import { Link } from "react-router-dom";
import { alertText, useDismissedAlerts } from "../alerts";
import { useFormat } from "../format";
import type { AlertItem } from "../types";

const ICONS = { danger: "🚨", warning: "⚠️", info: "ℹ️" };

/** Avisos del mes: presupuestos, gastos fuera de lo habitual y riesgo de cerrar en negativo. */
export default function AlertsPanel({ period, items }: { period: string; items: AlertItem[] }) {
  const fmt = useFormat();
  const { dismissed, dismiss, restore } = useDismissedAlerts();
  const visible = items.filter((item) => !dismissed.has(item.id));
  const hidden = items.length - visible.length;
  if (items.length === 0) return null;

  return (
    <section className="card alerts" aria-label="Alertas">
      <h2>Alertas</h2>
      <ul className="alert-list">
        {visible.map((item) => {
          const text = alertText(item, period, fmt);
          return (
            <li key={item.id} className={`alert-item ${item.severity}`}>
              <span aria-hidden="true">{ICONS[item.severity]}</span>
              <div>
                <strong>{text.title}</strong>
                <div>{text.detail}</div>
                <Link to={text.to}>Ver detalle</Link>
              </div>
              <button type="button" className="ghost" aria-label={`Descartar: ${text.title}`} onClick={() => dismiss(item.id)}>
                ×
              </button>
            </li>
          );
        })}
      </ul>
      {visible.length === 0 && <p className="muted">No hay alertas pendientes.</p>}
      {hidden > 0 && (
        <p className="hint alerts-restore">
          {hidden} descartada(s). <button type="button" className="ghost" onClick={restore}>Mostrarlas de nuevo</button>
        </p>
      )}
    </section>
  );
}
