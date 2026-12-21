import { type FormEvent, useEffect, useRef, useState } from "react";
import { api } from "../api";
import MoneyInput from "../components/MoneyInput";
import { useToast } from "../components/toast";
import { EmptyState, MonthPicker, PageHeader, SearchInput, SortableTh, Status } from "../components/ui";
import { currentMonth, defaultDateFor, normalizeText, useFormat } from "../format";
import { notifyDataChanged, useAsync, useSort, useUrlParams } from "../hooks";
import type { Income, IncomeInput } from "../types";

const emptyForm = (month: string): IncomeInput => ({
  amount: 0,
  date: defaultDateFor(month),
  description: "",
  is_recurring: true,
});

export default function Incomes() {
  const fmt = useFormat();
  const notify = useToast();
  const [params, updateParams] = useUrlParams();
  const month = params.get("mes") ?? currentMonth();
  const search = params.get("q") ?? "";
  const sort = useSort(["fecha", "descripcion", "tipo", "monto"], "fecha");
  const setSearch = (q: string) => updateParams({ q }, { replace: true });
  const descriptionRef = useRef<HTMLInputElement>(null);
  const incomes = useAsync(() => api.incomes({ month }), [month]);
  const [form, setForm] = useState<IncomeInput>(emptyForm(month));
  const [editing, setEditing] = useState<number | null>(null);

  useEffect(() => {
    if (editing === null) setForm(emptyForm(month));
  }, [month, editing]);

  const monthItems = incomes.data ?? [];
  const needle = normalizeText(search.trim());
  const compare: Record<typeof sort.key, (a: Income, b: Income) => number> = {
    fecha: (a, b) => a.date.localeCompare(b.date),
    descripcion: (a, b) => a.description.localeCompare(b.description, "es"),
    tipo: (a, b) => Number(b.is_recurring) - Number(a.is_recurring),
    monto: (a, b) => a.amount - b.amount,
  };
  const items = monthItems
    .filter((i) => normalizeText(i.description).includes(needle))
    .sort((a, b) => compare[sort.key](a, b) * (sort.dir === "asc" ? 1 : -1));
  const total = items.reduce((sum, i) => sum + i.amount, 0);

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      if (editing === null) await api.createIncome(form);
      else await api.updateIncome(editing, form);
      notify({ text: editing === null ? "Ingreso agregado." : "Ingreso actualizado." });
      setEditing(null);
      setForm(emptyForm(month));
      incomes.reload();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  function edit(income: Income) {
    const { id, ...rest } = income;
    setEditing(id);
    setForm(rest);
  }

  async function remove(income: Income) {
    const { id, ...data } = income;
    try {
      await api.deleteIncome(id);
      if (editing === id) setEditing(null);
      incomes.reload();
      notify({
        text: `Se eliminó "${income.description}" (${fmt.money(income.amount)}).`,
        undo: async () => {
          await api.createIncome(data);
          notifyDataChanged();
        },
      });
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  async function copyRecurring() {
    try {
      const created = await api.copyRecurringIncomes(month);
      notify({
        text: created.length
          ? `Se copiaron ${created.length} ingreso(s) fijo(s) del mes anterior.`
          : "No había ingresos fijos nuevos para copiar.",
      });
      incomes.reload();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  return (
    <>
      <PageHeader title="Ingresos">
        <MonthPicker value={month} onChange={(value) => updateParams({ mes: value })} />
        <button type="button" onClick={copyRecurring}>Copiar fijos del mes anterior</button>
      </PageHeader>

      <form className="card form-grid" onSubmit={submit}>
        <h2 className="span-all">{editing === null ? "Nuevo ingreso" : "Editar ingreso"}</h2>
        <label>
          Descripción
          <input
            ref={descriptionRef}
            required
            placeholder="Salario, freelance, alquiler…"
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
          />
        </label>
        <label>
          Monto
          <MoneyInput required value={form.amount} onChange={(amount) => setForm({ ...form, amount })} />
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
          <SearchInput value={search} onChange={setSearch} />
          <span className="spacer" />
          <span>{needle ? "Total filtrado" : "Total del mes"}: <strong>{fmt.money(total)}</strong></span>
        </div>
        <Status loading={incomes.loading && !incomes.data} error={incomes.error} />
        {items.length === 0 ? (
          !incomes.loading &&
          !incomes.error &&
          (needle && monthItems.length > 0 ? (
            <EmptyState message="Ningún ingreso coincide con la búsqueda.">
              <button type="button" className="ghost" onClick={() => setSearch("")}>Limpiar búsqueda</button>
            </EmptyState>
          ) : (
            <EmptyState message={`No hay ingresos en ${fmt.month(month)}.`}>
              <button type="button" onClick={() => descriptionRef.current?.focus()}>Cargar el primero</button>
              <button type="button" className="ghost" onClick={copyRecurring}>Copiar fijos del mes anterior</button>
            </EmptyState>
          ))
        ) : (
          <table>
            <thead>
              <tr>
                <SortableTh column="fecha" sort={sort}>Fecha</SortableTh>
                <SortableTh column="descripcion" sort={sort}>Descripción</SortableTh>
                <SortableTh column="tipo" sort={sort}>Tipo</SortableTh>
                <SortableTh column="monto" sort={sort} className="num">Monto</SortableTh>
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
