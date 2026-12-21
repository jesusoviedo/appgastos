import { useState } from "react";
import { api } from "../api";
import { useFormat } from "../format";
import { notifyDataChanged, useAsync } from "../hooks";
import type { Category } from "../types";
import Dialog from "./Dialog";
import MoneyInput from "./MoneyInput";
import { useToast } from "./toast";
import { Status } from "./ui";

interface Props {
  kind: "expense" | "income";
  month: string;
  categories: Category[];
  onClose: () => void;
}

/** Lista lo que se copiaría del mes anterior para ajustar montos o descartar antes de copiar. */
export default function RecurringReview({ kind, month, categories, onClose }: Props) {
  const fmt = useFormat();
  const notify = useToast();
  const isExpense = kind === "expense";
  const candidates = useAsync(
    () => (isExpense ? api.recurringExpenses(month) : api.recurringIncomes(month)),
    [kind, month],
  );
  // Montos editados y filas descartadas, por id del movimiento de origen.
  const [amounts, setAmounts] = useState<Record<number, number>>({});
  const [skipped, setSkipped] = useState<Set<number>>(new Set());
  const [saving, setSaving] = useState(false);

  const items = candidates.data ?? [];
  const categoryById = new Map(categories.map((c) => [c.id, c]));
  const chosen = items.filter((c) => !skipped.has(c.source_id));
  const amountOf = (id: number, original: number) => amounts[id] ?? original;
  const noun = isExpense ? "gasto" : "ingreso";

  function toggle(id: number) {
    setSkipped((current) => {
      const next = new Set(current);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  }

  async function copy() {
    setSaving(true);
    try {
      const payload = chosen.map((c) => ({ source_id: c.source_id, amount: amountOf(c.source_id, c.amount) }));
      const created = await (isExpense
        ? api.copyRecurringExpenses(month, payload)
        : api.copyRecurringIncomes(month, payload));
      notify({ text: `Se copiaron ${created.length} ${noun}(s) del mes anterior.` });
      notifyDataChanged();
      onClose();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
      setSaving(false);
    }
  }

  return (
    <Dialog title={`Copiar ${isExpense ? "gastos frecuentes" : "ingresos fijos"} a ${fmt.month(month)}`} onClose={onClose} wide>
      <Status loading={candidates.loading && !candidates.data} error={candidates.error} />
      {candidates.data && items.length === 0 && (
        <p className="muted">No hay {isExpense ? "gastos frecuentes" : "ingresos fijos"} nuevos para copiar desde el mes anterior.</p>
      )}
      {items.length > 0 && (
        <>
          <p className="muted">Ajustá los montos o quitá lo que no se repite este mes.</p>
          <div className="dialog-scroll">
            <table className="cards">
              <thead>
                <tr>
                  <th />
                  <th>Descripción</th>
                  <th>Categoría</th>
                  <th>Fecha</th>
                  <th className="num">Monto</th>
                </tr>
              </thead>
              <tbody>
                {items.map((c) => {
                  const category = c.category_id === null ? undefined : categoryById.get(c.category_id);
                  const off = skipped.has(c.source_id);
                  return (
                    <tr key={c.source_id} className={off ? "off" : undefined}>
                      <td className="col-check">
                        <input
                          type="checkbox"
                          aria-label={`Copiar ${c.description}`}
                          checked={!off}
                          onChange={() => toggle(c.source_id)}
                        />
                      </td>
                      <td className="col-title">{c.description}</td>
                      <td className="col-cat">
                        {category ? (
                          <>
                            <span className="dot" style={{ background: category.color }} /> {category.name}
                          </>
                        ) : (
                          <span className="muted">Sin categoría</span>
                        )}
                      </td>
                      <td className="col-date">{fmt.date(c.date)}</td>
                      <td className="col-amount num">
                        {c.currency && <span className="muted small">{c.currency} </span>}
                        <MoneyInput
                          aria-label={`Monto de ${c.description}`}
                          decimals={c.currency ? 2 : undefined}
                          disabled={off}
                          value={amountOf(c.source_id, c.amount)}
                          onChange={(value) => setAmounts({ ...amounts, [c.source_id]: value })}
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
      <div className="dialog-actions">
        <button type="button" className="ghost" onClick={onClose}>
          {items.length > 0 ? "Cancelar" : "Cerrar"}
        </button>
        {items.length > 0 && (
          <button
            type="button"
            disabled={saving || chosen.length === 0 || chosen.some((c) => amountOf(c.source_id, c.amount) <= 0)}
            onClick={copy}
          >
            Copiar {chosen.length} {noun}(s)
          </button>
        )}
      </div>
    </Dialog>
  );
}
