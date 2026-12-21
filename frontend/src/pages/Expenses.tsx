import { type FormEvent, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api } from "../api";
import DescriptionInput from "../components/DescriptionInput";
import ExportDialog from "../components/ExportDialog";
import MoneyInput from "../components/MoneyInput";
import RecurringReview from "../components/RecurringReview";
import { useToast } from "../components/toast";
import { EmptyState, MonthPicker, PageHeader, SearchInput, SortableTh, Status } from "../components/ui";
import { currentMonth, defaultDateFor, normalizeText, useFormat } from "../format";
import { notifyDataChanged, useAsync, useSort, useUrlParams } from "../hooks";
import type { Expense, ExpenseInput, Suggestion } from "../types";

const emptyForm = (month: string, categoryId?: number): ExpenseInput => ({
  amount: 0,
  date: defaultDateFor(month),
  description: "",
  category_id: categoryId ?? 0,
  is_recurring: false,
});

export default function Expenses() {
  const fmt = useFormat();
  const notify = useToast();
  const [params, updateParams] = useUrlParams();
  const month = params.get("mes") ?? currentMonth();
  const categoryFilter = Number(params.get("categoria")) || "";
  const typeFilter = params.get("tipo") ?? "";
  const search = params.get("q") ?? "";
  const sort = useSort(["fecha", "descripcion", "categoria", "tipo", "monto"], "fecha");
  const setFilter = (patch: Record<string, string>) => updateParams(patch, { replace: true });

  const categories = useAsync(() => api.categories(), []);
  const expenses = useAsync(() => api.expenses({ month }), [month]);
  const descriptionRef = useRef<HTMLInputElement>(null);
  const [dialog, setDialog] = useState<"review" | "export" | null>(null);
  // Última descripción que completó el formulario, para no pisar lo que el usuario ajuste después.
  const autofilled = useRef("");

  // El botón "+ Gasto" del celular llega con { nuevo: true } para dejar el formulario listo.
  const location = useLocation();
  const navigate = useNavigate();
  useEffect(() => {
    if (!(location.state as { nuevo?: boolean } | null)?.nuevo) return;
    descriptionRef.current?.focus();
    navigate({ pathname: location.pathname, search: location.search }, { replace: true, state: null });
  }, [location.key]);

  const [form, setForm] = useState<ExpenseInput>(emptyForm(month));
  const [editing, setEditing] = useState<number | null>(null);

  const firstCategory = categories.data?.[0]?.id;
  useEffect(() => {
    if (editing === null) setForm(emptyForm(month, firstCategory));
  }, [month, firstCategory, editing]);

  const categoryById = new Map((categories.data ?? []).map((c) => [c.id, c]));
  const monthItems = expenses.data ?? [];
  const needle = normalizeText(search.trim());
  const compare: Record<typeof sort.key, (a: Expense, b: Expense) => number> = {
    fecha: (a, b) => a.date.localeCompare(b.date),
    descripcion: (a, b) => a.description.localeCompare(b.description, "es"),
    categoria: (a, b) =>
      (categoryById.get(a.category_id)?.name ?? "").localeCompare(categoryById.get(b.category_id)?.name ?? "", "es"),
    tipo: (a, b) => Number(b.is_recurring) - Number(a.is_recurring),
    monto: (a, b) => a.amount - b.amount,
  };
  const items = monthItems
    .filter(
      (e) =>
        (categoryFilter === "" || e.category_id === categoryFilter) &&
        (typeFilter === "" || e.is_recurring === (typeFilter === "frecuente")) &&
        normalizeText(e.description).includes(needle),
    )
    .sort((a, b) => compare[sort.key](a, b) * (sort.dir === "asc" ? 1 : -1));
  const filtered = categoryFilter !== "" || typeFilter !== "" || needle !== "";
  const total = items.reduce((sum, e) => sum + e.amount, 0);
  const recurringTotal = items.filter((e) => e.is_recurring).reduce((sum, e) => sum + e.amount, 0);

  function autofill(match: Suggestion) {
    if (editing !== null || autofilled.current === match.description) return;
    autofilled.current = match.description;
    setForm((current) => ({
      ...current,
      category_id: match.category_id ?? current.category_id,
      amount: current.amount || match.amount,
      is_recurring: match.is_recurring,
    }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    autofilled.current = "";
    try {
      if (editing === null) await api.createExpense(form);
      else await api.updateExpense(editing, form);
      notify({ text: editing === null ? "Gasto agregado." : "Gasto actualizado." });
      setEditing(null);
      setForm(emptyForm(month, form.category_id));
      expenses.reload();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  function edit(expense: Expense) {
    const { id, ...rest } = expense;
    autofilled.current = "";
    setEditing(id);
    setForm(rest);
  }

  async function remove(expense: Expense) {
    const { id, ...data } = expense;
    try {
      await api.deleteExpense(id);
      if (editing === id) setEditing(null);
      expenses.reload();
      notify({
        text: `Se eliminó "${expense.description}" (${fmt.money(expense.amount)}).`,
        undo: async () => {
          await api.createExpense(data);
          notifyDataChanged();
        },
      });
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  return (
    <>
      <PageHeader title="Gastos">
        <MonthPicker value={month} onChange={(value) => updateParams({ mes: value })} />
        <button type="button" className="ghost" onClick={() => setDialog("export")}>Exportar CSV</button>
        <button type="button" onClick={() => setDialog("review")}>Copiar frecuentes del mes anterior</button>
      </PageHeader>
      {dialog === "review" && (
        <RecurringReview kind="expense" month={month} categories={categories.data ?? []} onClose={() => setDialog(null)} />
      )}
      {dialog === "export" && <ExportDialog kind="expenses" month={month} onClose={() => setDialog(null)} />}

      <form className="card form-grid" onSubmit={submit}>
        <h2 className="span-all">{editing === null ? "Nuevo gasto" : "Editar gasto"}</h2>
        <label>
          Descripción
          <DescriptionInput
            kind="expense"
            inputRef={descriptionRef}
            value={form.description}
            onChange={(description) => setForm((current) => ({ ...current, description }))}
            onMatch={autofill}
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
          <SearchInput value={search} onChange={(q) => setFilter({ q })} />
          <label className="inline">
            Categoría
            <select value={categoryFilter} onChange={(e) => setFilter({ categoria: e.target.value })}>
              <option value="">Todas</option>
              {(categories.data ?? []).map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </label>
          <label className="inline">
            Tipo
            <select value={typeFilter} onChange={(e) => setFilter({ tipo: e.target.value })}>
              <option value="">Todos</option>
              <option value="frecuente">Frecuentes</option>
              <option value="variable">Variables</option>
            </select>
          </label>
          <span className="spacer" />
          <span>
            Total: <strong>{fmt.money(total)}</strong> <span className="muted">(frecuentes {fmt.money(recurringTotal)})</span>
          </span>
        </div>
        <Status loading={expenses.loading && !expenses.data} error={expenses.error} />
        {items.length === 0 ? (
          !expenses.loading &&
          !expenses.error &&
          (filtered && monthItems.length > 0 ? (
            <EmptyState message="Ningún gasto coincide con la búsqueda o los filtros.">
              <button type="button" className="ghost" onClick={() => setFilter({ q: "", categoria: "", tipo: "" })}>
                Limpiar filtros
              </button>
            </EmptyState>
          ) : (
            <EmptyState message={`No hay gastos en ${fmt.month(month)}.`}>
              <button type="button" onClick={() => descriptionRef.current?.focus()}>Cargar el primero</button>
              <button type="button" className="ghost" onClick={() => setDialog("review")}>Copiar frecuentes del mes anterior</button>
            </EmptyState>
          ))
        ) : (
          <table className="cards">
            <thead>
              <tr>
                <SortableTh column="fecha" sort={sort}>Fecha</SortableTh>
                <SortableTh column="descripcion" sort={sort}>Descripción</SortableTh>
                <SortableTh column="categoria" sort={sort}>Categoría</SortableTh>
                <SortableTh column="tipo" sort={sort}>Tipo</SortableTh>
                <SortableTh column="monto" sort={sort} className="num">Monto</SortableTh>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((e) => {
                const category = categoryById.get(e.category_id);
                return (
                  <tr key={e.id} className={editing === e.id ? "selected" : ""}>
                    <td className="col-date">{fmt.date(e.date)}</td>
                    <td className="col-title">{e.description}</td>
                    <td className="col-cat">
                      <span className="dot" style={{ background: category?.color ?? "#ccc" }} /> {category?.name}
                    </td>
                    <td className="col-type">{e.is_recurring ? <span className="tag">Frecuente</span> : "Variable"}</td>
                    <td className="col-amount num">{fmt.money(e.amount)}</td>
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
