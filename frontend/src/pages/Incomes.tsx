import { type FormEvent, useEffect, useRef, useState } from "react";
import { api, NetworkError } from "../api";
import DescriptionInput from "../components/DescriptionInput";
import ExportDialog from "../components/ExportDialog";
import CurrencyFields from "../components/CurrencyFields";
import RecurringReview from "../components/RecurringReview";
import { useToast } from "../components/toast";
import { EmptyState, MonthPicker, PageHeader, SearchInput, SortableTh, Status } from "../components/ui";
import { baseAmount, currentMonth, defaultDateFor, normalizeText, useFormat } from "../format";
import { notifyDataChanged, useAsync, useSort, useUrlParams } from "../hooks";
import { enqueue } from "../offlineQueue";
import type { Income, IncomeInput, Suggestion } from "../types";

const emptyForm = (month: string): IncomeInput => ({
  amount: 0,
  date: defaultDateFor(month),
  description: "",
  is_recurring: true,
  category_id: null,
  account_id: null,
  currency: null,
  exchange_rate: null,
});

export default function Incomes() {
  const fmt = useFormat();
  const notify = useToast();
  const [params, updateParams] = useUrlParams();
  const month = params.get("mes") ?? currentMonth();
  const search = params.get("q") ?? "";
  // "" = todas, "sin" = sin categoría, o el id de una categoría.
  const categoryFilter = params.get("categoria") ?? "";
  const sort = useSort(["fecha", "descripcion", "categoria", "tipo", "monto"], "fecha");
  const setFilter = (patch: Record<string, string>) => updateParams(patch, { replace: true });
  const setSearch = (q: string) => setFilter({ q });
  const descriptionRef = useRef<HTMLInputElement>(null);
  const [dialog, setDialog] = useState<"review" | "export" | null>(null);
  const autofilled = useRef("");
  const incomes = useAsync(() => api.incomes({ month }), [month]);
  const categories = useAsync(() => api.incomeCategories(), []);
  const accounts = useAsync(() => api.accounts(), []);
  const accountById = new Map((accounts.data ?? []).map((a) => [a.id, a]));
  const categoryById = new Map((categories.data ?? []).map((c) => [c.id, c]));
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
    categoria: (a, b) =>
      (categoryById.get(a.category_id ?? 0)?.name ?? "").localeCompare(
        categoryById.get(b.category_id ?? 0)?.name ?? "",
        "es",
      ),
    tipo: (a, b) => Number(b.is_recurring) - Number(a.is_recurring),
    monto: (a, b) => baseAmount(a) - baseAmount(b),
  };
  const matchesCategory = (i: Income) =>
    categoryFilter === "" || (categoryFilter === "sin" ? i.category_id === null : i.category_id === Number(categoryFilter));
  const filtered = categoryFilter !== "" || needle !== "";
  const items = monthItems
    .filter((i) => matchesCategory(i) && normalizeText(i.description).includes(needle))
    .sort((a, b) => compare[sort.key](a, b) * (sort.dir === "asc" ? 1 : -1));
  const total = items.reduce((sum, i) => sum + baseAmount(i), 0);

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
      let queued = false;
      if (editing === null) {
        const key = crypto.randomUUID();
        try {
          await api.createIncome(form, key);
        } catch (err) {
          if (!(err instanceof NetworkError)) throw err;
          enqueue("income", form, key);
          queued = true;
        }
      } else await api.updateIncome(editing, form);
      notify({
        text: queued
          ? "Sin conexión: el ingreso se guardó en este dispositivo y se enviará al volver la red."
          : editing === null
            ? "Ingreso agregado."
            : "Ingreso actualizado.",
      });
      setEditing(null);
      setForm(emptyForm(month));
      incomes.reload();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  function edit(income: Income) {
    const { id, ...rest } = income;
    autofilled.current = "";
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
        text: `Se eliminó "${income.description}" (${fmt.moneyIn(income.amount, income.currency)}).`,
        undo: async () => {
          await api.createIncome(data);
          notifyDataChanged();
        },
      });
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  return (
    <>
      <PageHeader title="Ingresos">
        <MonthPicker value={month} onChange={(value) => updateParams({ mes: value })} />
        <button type="button" className="ghost" onClick={() => setDialog("export")}>Exportar CSV</button>
        <button type="button" onClick={() => setDialog("review")}>Copiar fijos del mes anterior</button>
      </PageHeader>
      {dialog === "review" && (
        <RecurringReview kind="income" month={month} categories={categories.data ?? []} onClose={() => setDialog(null)} />
      )}
      {dialog === "export" && <ExportDialog kind="incomes" month={month} onClose={() => setDialog(null)} />}

      <form className="card form-grid" onSubmit={submit}>
        <h2 className="span-all">{editing === null ? "Nuevo ingreso" : "Editar ingreso"}</h2>
        <label>
          Descripción
          <DescriptionInput
            kind="income"
            inputRef={descriptionRef}
            placeholder="Salario, freelance, alquiler…"
            value={form.description}
            onChange={(description) => setForm((current) => ({ ...current, description }))}
            onMatch={autofill}
          />
        </label>
        <CurrencyFields value={form} onChange={(patch) => setForm((current) => ({ ...current, ...patch }))} />
        <label>
          Fecha
          <input required type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
        </label>
        <label>
          Categoría
          <select
            value={form.category_id ?? ""}
            onChange={(e) => setForm({ ...form, category_id: e.target.value ? Number(e.target.value) : null })}
          >
            <option value="">Sin categoría</option>
            {(categories.data ?? []).map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </label>
        <label>
          Cuenta
          <select
            value={form.account_id ?? ""}
            onChange={(e) => setForm({ ...form, account_id: e.target.value ? Number(e.target.value) : null })}
          >
            <option value="">Sin cuenta</option>
            {(accounts.data ?? []).map((a) => (
              <option key={a.id} value={a.id}>{a.name}</option>
            ))}
          </select>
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
          <label className="inline">
            Categoría
            <select value={categoryFilter} onChange={(e) => setFilter({ categoria: e.target.value })}>
              <option value="">Todas</option>
              <option value="sin">Sin categoría</option>
              {(categories.data ?? []).map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </label>
          <span className="spacer" />
          <span>{filtered ? "Total filtrado" : "Total del mes"}: <strong>{fmt.money(total)}</strong></span>
        </div>
        <Status loading={incomes.loading && !incomes.data} error={incomes.error} />
        {items.length === 0 ? (
          !incomes.loading &&
          !incomes.error &&
          (filtered && monthItems.length > 0 ? (
            <EmptyState message="Ningún ingreso coincide con la búsqueda o el filtro.">
              <button type="button" className="ghost" onClick={() => setFilter({ q: "", categoria: "" })}>
                Limpiar filtros
              </button>
            </EmptyState>
          ) : (
            <EmptyState message={`No hay ingresos en ${fmt.month(month)}.`}>
              <button type="button" onClick={() => descriptionRef.current?.focus()}>Cargar el primero</button>
              <button type="button" className="ghost" onClick={() => setDialog("review")}>Copiar fijos del mes anterior</button>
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
              {items.map((i) => {
                const category = i.category_id === null ? undefined : categoryById.get(i.category_id);
                return (
                <tr key={i.id} className={editing === i.id ? "selected" : ""}>
                  <td className="col-date">{fmt.date(i.date)}</td>
                  <td className="col-title">
                    {i.description}
                    {accountById.get(i.account_id ?? 0) && (
                      <span className="muted small"> · {accountById.get(i.account_id ?? 0)?.name}</span>
                    )}
                  </td>
                  <td className="col-cat">
                    {category ? (
                      <>
                        <span className="dot" style={{ background: category.color }} /> {category.name}
                      </>
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </td>
                  <td className="col-type">{i.is_recurring ? <span className="tag">Fijo</span> : "Extra"}</td>
                  <td className="col-amount num">
                    {fmt.moneyIn(i.amount, i.currency)}
                    {i.currency && <div className="muted small">{fmt.money(baseAmount(i))}</div>}
                  </td>
                  <td className="row-actions">
                    <button type="button" className="ghost" onClick={() => edit(i)}>Editar</button>
                    <button type="button" className="ghost danger" onClick={() => remove(i)}>Eliminar</button>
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
