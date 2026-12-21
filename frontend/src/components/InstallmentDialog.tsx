import { useState } from "react";
import { api } from "../api";
import { useFormat } from "../format";
import { notifyDataChanged, useAsync } from "../hooks";
import type { Category } from "../types";
import Dialog from "./Dialog";
import { useToast } from "./toast";
import { Status } from "./ui";

interface Props {
  planId: number;
  categories: Category[];
  onClose: () => void;
}

/** Detalle de una compra en cuotas, con la opción de cancelar lo que falta o todo. */
export default function InstallmentDialog({ planId, categories, onClose }: Props) {
  const fmt = useFormat();
  const notify = useToast();
  const plan = useAsync(() => api.installment(planId), [planId]);
  const [busy, setBusy] = useState(false);
  const p = plan.data;
  const category = categories.find((c) => c.id === p?.category_id);
  const today = new Date().toISOString().slice(0, 10);
  const pending = p ? p.installments.filter((e) => e.date > today).length : 0;

  async function remove(scope: "all" | "pending") {
    setBusy(true);
    try {
      await api.deleteInstallment(planId, scope);
      notify({ text: scope === "all" ? "Se eliminó la compra en cuotas." : "Se eliminaron las cuotas pendientes." });
      notifyDataChanged();
      onClose();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
      setBusy(false);
    }
  }

  return (
    <Dialog title={p ? `Compra en cuotas: ${p.description}` : "Compra en cuotas"} onClose={onClose} wide>
      <Status loading={plan.loading && !p} error={plan.error} />
      {p && (
        <>
          <p>
            {fmt.moneyIn(p.total_amount, p.currency)} en {p.count} cuotas · {category?.name ?? "—"} · pagadas {p.paid} de{" "}
            {p.count}
            {p.remaining_amount > 0 && <> · falta {fmt.moneyIn(p.remaining_amount, p.currency)}</>}
          </p>
          <div className="dialog-scroll">
            <table>
              <thead>
                <tr>
                  <th>Cuota</th>
                  <th>Fecha</th>
                  <th>Estado</th>
                  <th className="num">Monto</th>
                </tr>
              </thead>
              <tbody>
                {p.installments.map((e) => (
                  <tr key={e.id}>
                    <td>{e.installment_number}/{p.count}</td>
                    <td>{fmt.date(e.date)}</td>
                    <td>{e.date > today ? <span className="muted">Pendiente</span> : "Pagada"}</td>
                    <td className="num">{fmt.moneyIn(e.amount, e.currency)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      <div className="dialog-actions">
        <button type="button" className="ghost" onClick={onClose}>Cerrar</button>
        {pending > 0 && pending < (p?.count ?? 0) && (
          <button type="button" className="ghost danger" disabled={busy} onClick={() => remove("pending")}>
            Cancelar las {pending} pendientes
          </button>
        )}
        <button type="button" className="danger-solid" disabled={busy || !p} onClick={() => remove("all")}>
          Eliminar toda la compra
        </button>
      </div>
    </Dialog>
  );
}
