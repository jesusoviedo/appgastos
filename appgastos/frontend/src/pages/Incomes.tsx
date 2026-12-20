import { type FormEvent, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import { MonthPicker, PageHeader, Status } from "../components/ui";
import { currentMonth, defaultDateFor, useFormat } from "../format";
import { useAsync } from "../hooks";
import type { Income, IncomeInput } from "../types";

const emptyForm = (month: string): IncomeInput => ({
  amount: 0,
  date: defaultDateFor(month),
  description: "",
  is_recurring: true,
});

export default function Incomes() {
  const fmt = useFormat();
  const [params, setParams] = useSearchParams();
  const month = params.get("mes") ?? currentMonth();
  const incomes = useAsync(() => api.incomes({ month }), [month]);
  const [form, setForm] = useState<IncomeInput>(emptyForm(month));
  const [editing, setEditing] = useState<number | null>(null);
  const [message, setMessage] = useState<{ type: "error" | "info"; text: string } | null>(null);

  useEffect(() => {
    if (editing === null) setForm(emptyForm(month));
  }, [month, editing]);

  const items = incomes.data ?? [];
  const total = items.reduce((sum, i) => sum + i.amount, 0);

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      if (editing === null) await api.createIncome(form);
      else await api.updateIncome(editing, form);
      setMessage({ type: "info", text: editing === null ? "Ingreso agregado." : "Ingreso actualizado." });
      setEditing(null);
      setForm(emptyForm(month));
      incomes.reload();
    } catch (err) {
      setMessage({ type: "error", text: (err as Error).message });
    }
  }

  function edit(income: Income) {
    const { id, ...rest } = income;
    setEditing(id);
    setForm(rest);
  }

  async function remove(income: Income) {
    if (!window.confirm(`¿Eliminar "${income.description}" por ${fmt.money(income.amount)}?`)) return;
    try {
      await api.deleteIncome(income.id);
      incomes.reload();
    } catch (err) {
      setMessage({ type: "error", text: (err as Error).message });
    }
  }

  async function copyRecurring() {
    try {
      const created = await api.copyRecurringIncomes(month);
      setMessage({
        type: "info",
        text: created.length
          ? `Se copiaron ${created.length} ingreso(s) fijo(s) del mes anterior.`
          : "No había ingresos fijos nuevos para copiar.",
      });
      incomes.reload();
    } catch (err) {
      setMessage({ type: "error", text: (err as Error).message });
    }
  }

  return (
    <>
      <PageHeader title="Ingresos">
        <MonthPicker value={month} onChange={(value) => setParams({ mes: value })} />
        <button type="button" onClick={copyRecurring}>Copiar fijos del mes anterior</button>
      </PageHeader>

      {message && (
        <div className={`alert ${message.type}`} onClick={() => setMessage(null)}>
          {message.text}
        </div>
      )}

      <form className="card form-grid" onSubmit={submit}>
        <h2 className="span-all">{editing === null ? "Nuevo ingreso" : "Editar ingreso"}</h2>
        <label>
          Descripción
          <input
            required
            placeholder="Salario, freelance, alquiler…"
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
          />
        </label>
        <label>
          Monto
          <input
            required
            type="number"
            min={0}
            step="any"
            value={form.amount || ""}
            onChange={(e) => setForm({ ...form, amount: Number(e.target.value) })}
          />
        </label>
        <label>
          Fecha
          <input required type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
        </label>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={form.is_recurring}
            onChange={(e) => setForm({ ...form, is_recurring: e.target.checked })}
          />
          Ingreso fijo mensual
        </label>
        <div className="form-actions">
          <button type="submit">{editing === null ? "Agregar" : "Guardar cambios"}</button>
          {editing !== null && (
            <button type="button" className="ghost" onClick={() => setEditing(null)}>Cancelar</button>
          )}
        </div>
      </form>

      <section className="card">
        <div className="toolbar">
          <span className="spacer" />
          <span>Total del mes: <strong>{fmt.money(total)}</strong></span>
        </div>
        <Status loading={incomes.loading && !incomes.data} error={incomes.error} />
        {items.length === 0 && !incomes.loading ? (
          <p className="muted">No hay ingresos cargados en este mes.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Fecha</th>
                <th>Descripción</th>
                <th>Tipo</th>
                <th className="num">Monto</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((i) => (
                <tr key={i.id} className={editing === i.id ? "selected" : ""}>
                  <td>{fmt.date(i.date)}</td>
                  <td>{i.description}</td>
                  <td>{i.is_recurring ? <span className="tag">Fijo</span> : "Extra"}</td>
                  <td className="num">{fmt.money(i.amount)}</td>
                  <td className="row-actions">
                    <button type="button" className="ghost" onClick={() => edit(i)}>Editar</button>
                    <button type="button" className="ghost danger" onClick={() => remove(i)}>Eliminar</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </>
  );
}
