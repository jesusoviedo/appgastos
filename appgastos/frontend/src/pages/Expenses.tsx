import { type FormEvent, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import { MonthPicker, PageHeader, Status } from "../components/ui";
import { currentMonth, defaultDateFor, useFormat } from "../format";
import { useAsync } from "../hooks";
import type { Expense, ExpenseInput } from "../types";

const emptyForm = (month: string, categoryId?: number): ExpenseInput => ({
  amount: 0,
  date: defaultDateFor(month),
  description: "",
  category_id: categoryId ?? 0,
  is_recurring: false,
});

export default function Expenses() {
  const fmt = useFormat();
  const [params, setParams] = useSearchParams();
  const month = params.get("mes") ?? currentMonth();
  const [categoryFilter, setCategoryFilter] = useState<number | "">("");
  const [typeFilter, setTypeFilter] = useState<"" | "true" | "false">("");

  const categories = useAsync(() => api.categories(), []);
  const expenses = useAsync(
    () =>
      api.expenses({
        month,
        category_id: categoryFilter === "" ? undefined : categoryFilter,
        is_recurring: typeFilter === "" ? undefined : typeFilter === "true",
      }),
    [month, categoryFilter, typeFilter],
  );

  const [form, setForm] = useState<ExpenseInput>(emptyForm(month));
  const [editing, setEditing] = useState<number | null>(null);
  const [message, setMessage] = useState<{ type: "error" | "info"; text: string } | null>(null);

  const firstCategory = categories.data?.[0]?.id;
  useEffect(() => {
    if (editing === null) setForm(emptyForm(month, firstCategory));
  }, [month, firstCategory, editing]);

  const categoryById = new Map((categories.data ?? []).map((c) => [c.id, c]));
  const items = expenses.data ?? [];
  const total = items.reduce((sum, e) => sum + e.amount, 0);
  const recurringTotal = items.filter((e) => e.is_recurring).reduce((sum, e) => sum + e.amount, 0);

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      if (editing === null) await api.createExpense(form);
      else await api.updateExpense(editing, form);
      setMessage({ type: "info", text: editing === null ? "Gasto agregado." : "Gasto actualizado." });
      setEditing(null);
      setForm(emptyForm(month, form.category_id));
      expenses.reload();
    } catch (err) {
      setMessage({ type: "error", text: (err as Error).message });
    }
  }

  function edit(expense: Expense) {
    const { id, ...rest } = expense;
    setEditing(id);
    setForm(rest);
  }

  async function remove(expense: Expense) {
    if (!window.confirm(`¿Eliminar "${expense.description}" por ${fmt.money(expense.amount)}?`)) return;
    try {
      await api.deleteExpense(expense.id);
      expenses.reload();
    } catch (err) {
      setMessage({ type: "error", text: (err as Error).message });
    }
  }

  async function copyRecurring() {
    try {
      const created = await api.copyRecurringExpenses(month);
      setMessage({
        type: "info",
        text: created.length
          ? `Se copiaron ${created.length} gasto(s) frecuente(s) del mes anterior.`
          : "No había gastos frecuentes nuevos para copiar.",
      });
      expenses.reload();
    } catch (err) {
      setMessage({ type: "error", text: (err as Error).message });
    }
  }

  return (
    <>
      <PageHeader title="Gastos">
        <MonthPicker value={month} onChange={(value) => setParams({ mes: value })} />
        <button type="button" onClick={copyRecurring}>Copiar frecuentes del mes anterior</button>
      </PageHeader>

      {message && (
        <div className={`alert ${message.type}`} onClick={() => setMessage(null)}>
          {message.text}
        </div>
      )}

      <form className="card form-grid" onSubmit={submit}>
        <h2 className="span-all">{editing === null ? "Nuevo gasto" : "Editar gasto"}</h2>
        <label>
          Descripción
          <input required value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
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
        <label>
          Categoría
          <select
            required
            value={form.category_id || ""}
            onChange={(e) => setForm({ ...form, category_id: Number(e.target.value) })}
          >
            {(categories.data ?? []).map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </label>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={form.is_recurring}
            onChange={(e) => setForm({ ...form, is_recurring: e.target.checked })}
          />
          Gasto frecuente (se repite cada mes)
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
          <label className="inline">
            Categoría
            <select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value ? Number(e.target.value) : "")}>
              <option value="">Todas</option>
              {(categories.data ?? []).map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </label>
          <label className="inline">
            Tipo
            <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value as "" | "true" | "false")}>
              <option value="">Todos</option>
              <option value="true">Frecuentes</option>
              <option value="false">Variables</option>
            </select>
          </label>
          <span className="spacer" />
          <span>
            Total: <strong>{fmt.money(total)}</strong> <span className="muted">(frecuentes {fmt.money(recurringTotal)})</span>
          </span>
        </div>
        <Status loading={expenses.loading && !expenses.data} error={expenses.error} />
        {items.length === 0 && !expenses.loading ? (
          <p className="muted">No hay gastos para este filtro.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Fecha</th>
                <th>Descripción</th>
                <th>Categoría</th>
                <th>Tipo</th>
                <th className="num">Monto</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((e) => {
                const category = categoryById.get(e.category_id);
                return (
                  <tr key={e.id} className={editing === e.id ? "selected" : ""}>
                    <td>{fmt.date(e.date)}</td>
                    <td>{e.description}</td>
                    <td>
                      <span className="dot" style={{ background: category?.color ?? "#ccc" }} /> {category?.name}
                    </td>
                    <td>{e.is_recurring ? <span className="tag">Frecuente</span> : "Variable"}</td>
                    <td className="num">{fmt.money(e.amount)}</td>
                    <td className="row-actions">
                      <button type="button" className="ghost" onClick={() => edit(e)}>Editar</button>
                      <button type="button" className="ghost danger" onClick={() => remove(e)}>Eliminar</button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </section>
    </>
  );
}
