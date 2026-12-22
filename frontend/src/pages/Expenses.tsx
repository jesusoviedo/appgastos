import { type FormEvent, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, NetworkError } from "../api";
import DescriptionInput from "../components/DescriptionInput";
import ExportDialog from "../components/ExportDialog";
import CurrencyFields from "../components/CurrencyFields";
import InstallmentDialog from "../components/InstallmentDialog";
import RecurringReview from "../components/RecurringReview";
import TagsInput from "../components/TagsInput";
import { budgetCrossing, loadBudgets } from "../components/budgetAlert";
import { useToast } from "../components/toast";
import { EmptyState, MonthPicker, PageHeader, SearchInput, SortableTh, Status } from "../components/ui";
import { baseAmount, currentMonth, defaultDateFor, normalizeText, tagPath, useFormat } from "../format";
import { notifyDataChanged, useAsync, useSort, useUrlParams } from "../hooks";
import { enqueue } from "../offlineQueue";
import type { Expense, ExpenseInput, Suggestion } from "../types";

const emptyForm = (month: string, categoryId?: number): ExpenseInput => ({
  amount: 0,
  date: defaultDateFor(month),
  description: "",
  category_id: categoryId ?? 0,
  is_recurring: false,
  account_id: null,
  currency: null,
  exchange_rate: null,
  tags: [],
});

/** Convierte un gasto guardado en lo que acepta el formulario (y la API al crear). */
const toInput = (e: Expense): ExpenseInput => ({
  amount: e.amount,
  date: e.date,
  description: e.description,
  category_id: e.category_id,
  is_recurring: e.is_recurring,
  account_id: e.account_id,
  currency: e.currency,
  exchange_rate: e.exchange_rate,
  tags: e.tags.map((t) => t.name),
});

export default function Expenses() {
  const fmt = useFormat();
  const notify = useToast();
  const [params, updateParams] = useUrlParams();
  const month = params.get("mes") ?? currentMonth();
  const categoryFilter = Number(params.get("categoria")) || "";
  const tagFilter = Number(params.get("etiqueta")) || "";
  const accountFilter = Number(params.get("cuenta")) || "";
  const typeFilter = params.get("tipo") ?? "";
  const search = params.get("q") ?? "";
  const sort = useSort(["fecha", "descripcion", "categoria", "tipo", "monto"], "fecha");
  const setFilter = (patch: Record<string, string>) => updateParams(patch, { replace: true });

  const categories = useAsync(() => api.categories(), []);
  const accounts = useAsync(() => api.accounts(), []);
  const tagList = useAsync(() => api.tags(), []);
  const expenses = useAsync(() => api.expenses({ month }), [month]);
  const descriptionRef = useRef<HTMLInputElement>(null);
  const [scanning, setScanning] = useState(false);
  const [dialog, setDialog] = useState<"review" | "export" | null>(null);
  const [planId, setPlanId] = useState<number | null>(null);
  // Pago en cuotas: solo al crear un gasto nuevo.
  const [installments, setInstallments] = useState({ enabled: false, count: 3 });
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
  const accountById = new Map((accounts.data ?? []).map((a) => [a.id, a]));
  const monthItems = expenses.data ?? [];
  const needle = normalizeText(search.trim());
  const compare: Record<typeof sort.key, (a: Expense, b: Expense) => number> = {
    fecha: (a, b) => a.date.localeCompare(b.date),
    descripcion: (a, b) => a.description.localeCompare(b.description, "es"),
    categoria: (a, b) =>
      (categoryById.get(a.category_id)?.name ?? "").localeCompare(categoryById.get(b.category_id)?.name ?? "", "es"),
    tipo: (a, b) => Number(b.is_recurring) - Number(a.is_recurring),
    monto: (a, b) => baseAmount(a) - baseAmount(b),
  };
  const items = monthItems
    .filter(
      (e) =>
        (categoryFilter === "" || e.category_id === categoryFilter) &&
        (tagFilter === "" || e.tags.some((t) => t.id === tagFilter)) &&
        (accountFilter === "" || e.account_id === accountFilter) &&
        (typeFilter === "" || e.is_recurring === (typeFilter === "frecuente")) &&
        normalizeText(e.description).includes(needle),
    )
    .sort((a, b) => compare[sort.key](a, b) * (sort.dir === "asc" ? 1 : -1));
  const filtered =
    categoryFilter !== "" || typeFilter !== "" || tagFilter !== "" || accountFilter !== "" || needle !== "";
  const total = items.reduce((sum, e) => sum + baseAmount(e), 0);
  const recurringTotal = items.filter((e) => e.is_recurring).reduce((sum, e) => sum + baseAmount(e), 0);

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

  /** Lee la foto de un ticket en el servidor y completa el formulario; no guarda nada. */
  async function scan(file: File) {
    setScanning(true);
    try {
      const result = await api.scanReceipt(file);
      autofilled.current = result.description;
      setForm((current) => ({
        ...current,
        amount: result.amount ?? current.amount,
        date: result.date,
        description: result.description || current.description,
        category_id: result.category_id ?? current.category_id,
        currency: null,
        exchange_rate: null,
      }));
      const missing = [
        !result.found.amount && "el monto",
        !result.found.date && "la fecha",
        !result.found.merchant && "el comercio",
      ].filter(Boolean);
      notify(
        missing.length === 0
          ? { text: "Leí el ticket. Revisá los datos y guardá el gasto." }
          : { type: "warning", text: `Leí el ticket, pero no encontré ${missing.join(", ")}. Completalo a mano.` },
      );
    } catch (err) {
      notify({
        type: "error",
        text: err instanceof NetworkError ? "Para leer un ticket hace falta conexión." : (err as Error).message,
      });
    } finally {
      setScanning(false);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    autofilled.current = "";
    try {
      const budgetMonth = form.date.slice(0, 7);
      const before = navigator.onLine ? await loadBudgets(budgetMonth) : null;
      const inInstallments = editing === null && installments.enabled;
      let queued = false;
      if (inInstallments) {
        await api.createInstallment({
          description: form.description,
          total_amount: form.amount,
          count: installments.count,
          start_date: form.date,
          category_id: form.category_id,
          account_id: form.account_id,
          currency: form.currency,
          exchange_rate: form.exchange_rate,
          tags: form.tags,
        });
      } else if (editing === null) {
        const key = crypto.randomUUID();
        try {
          await api.createExpense(form, key);
        } catch (err) {
          if (!(err instanceof NetworkError)) throw err;
          // Sin conexión: queda en el dispositivo y se envía solo al volver la red.
          // Misma clave: si el servidor sí lo había guardado, el reenvío no lo duplica.
          enqueue("expense", form, key);
          queued = true;
        }
      } else await api.updateExpense(editing, form);
      notify({
        text: queued
          ? "Sin conexión: el gasto se guardó en este dispositivo y se enviará al volver la red."
          : inInstallments
            ? `Compra en ${installments.count} cuotas registrada.`
            : editing === null
              ? "Gasto agregado."
              : "Gasto actualizado.",
      });
      const warning = queued
        ? null
        : budgetCrossing(before, await loadBudgets(budgetMonth), form.category_id, fmt.money);
      if (warning) notify({ type: "warning", text: warning });
      setEditing(null);
      setInstallments({ enabled: false, count: installments.count });
      setForm(emptyForm(month, form.category_id));
      expenses.reload();
      tagList.reload();
      notifyDataChanged();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  function edit(expense: Expense) {
    autofilled.current = "";
    setEditing(expense.id);
    setForm(toInput(expense));
  }

  async function remove(expense: Expense) {
    const id = expense.id;
    const data = toInput(expense);
    try {
      await api.deleteExpense(id);
      if (editing === id) setEditing(null);
      expenses.reload();
      notify({
        text: `Se eliminó "${expense.description}" (${fmt.moneyIn(expense.amount, expense.currency)}).`,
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
      {planId !== null && (
        <InstallmentDialog planId={planId} categories={categories.data ?? []} onClose={() => setPlanId(null)} />
      )}

      <form className="card form-grid" onSubmit={submit}>
        <h2 className="span-all">{editing === null ? "Nuevo gasto" : "Editar gasto"}</h2>
        {editing === null && (
          <div className="scan-field span-all">
            <label className="button ghost" aria-disabled={scanning}>
              {scanning ? "Leyendo el ticket…" : "Escanear ticket"}
              <input
                type="file"
                accept="image/*"
                capture="environment"
                disabled={scanning}
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = "";
                  if (file) void scan(file);
                }}
              />
            </label>
            <span className="muted">Sacale una foto a un ticket y se completa el gasto; lo revisás antes de guardar.</span>
          </div>
        )}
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
        <CurrencyFields
          value={form}
          amountLabel={editing === null && installments.enabled ? "Monto total" : "Monto"}
          onChange={(patch) => setForm((current) => ({ ...current, ...patch }))}
        />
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
        <div className="field">
          <span className="field-label">Etiquetas</span>
          <TagsInput
            value={form.tags}
            onChange={(tags) => setForm({ ...form, tags })}
            suggestions={(tagList.data ?? []).map((t) => t.name)}
          />
        </div>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={form.is_recurring}
            disabled={editing === null && installments.enabled}
            onChange={(e) => setForm({ ...form, is_recurring: e.target.checked })}
          />
          Gasto frecuente (se repite cada mes)
        </label>
        {editing === null && (
          <div className="installments-field">
            <label className="checkbox">
              <input
                type="checkbox"
                checked={installments.enabled}
                onChange={(e) => {
                  setInstallments({ ...installments, enabled: e.target.checked });
                  if (e.target.checked) setForm((current) => ({ ...current, is_recurring: false }));
                }}
              />
              Pagar en cuotas
            </label>
            {installments.enabled && (
              <label className="inline">
                Cuotas
                <input
                  type="number"
                  min={2}
                  max={60}
                  required
                  aria-label="Cantidad de cuotas"
                  value={installments.count}
                  onChange={(e) => setInstallments({ ...installments, count: Number(e.target.value) })}
                />
              </label>
            )}
            {installments.enabled && installments.count >= 2 && form.amount > 0 && (
              <span className="hint">
                {installments.count} cuotas de ≈ {fmt.moneyIn(form.amount / installments.count, form.currency)}, una por
                mes desde la fecha elegida.
              </span>
            )}
          </div>
        )}
        <div className="form-actions">
          <button type="submit" disabled={editing === null && installments.enabled && installments.count < 2}>
            {editing === null ? "Agregar" : "Guardar cambios"}
          </button>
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
            Etiqueta
            <select value={tagFilter} onChange={(e) => setFilter({ etiqueta: e.target.value })}>
              <option value="">Todas</option>
              {(tagList.data ?? []).map((t) => (
                <option key={t.id} value={t.id}>{t.name}</option>
              ))}
            </select>
          </label>
          <label className="inline">
            Cuenta
            <select value={accountFilter} onChange={(e) => setFilter({ cuenta: e.target.value })}>
              <option value="">Todas</option>
              {(accounts.data ?? []).map((a) => (
                <option key={a.id} value={a.id}>{a.name}</option>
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
              <button type="button" className="ghost" onClick={() => setFilter({ q: "", categoria: "", tipo: "", etiqueta: "", cuenta: "" })}>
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
                    <td className="col-title">
                      {e.description}
                      {e.tags.length > 0 && (
                        <span className="chips">
                          {e.tags.map((t) => (
                            <Link key={t.id} className="chip" to={tagPath(t.id)}>{t.name}</Link>
                          ))}
                        </span>
                      )}
                      {accountById.get(e.account_id ?? 0) && (
                        <span className="muted small"> · {accountById.get(e.account_id ?? 0)?.name}</span>
                      )}
                    </td>
                    <td className="col-cat">
                      <span className="dot" style={{ background: category?.color ?? "#ccc" }} /> {category?.name}
                    </td>
                    <td className="col-type">
                      {e.is_recurring ? <span className="tag">Frecuente</span> : "Variable"}
                    </td>
                    <td className="col-amount num">
                      {fmt.moneyIn(e.amount, e.currency)}
                      {e.currency && <div className="muted small">{fmt.money(baseAmount(e))}</div>}
                    </td>
                    <td className="row-actions">
                      {e.installment_plan_id !== null && (
                        <button type="button" className="ghost" onClick={() => setPlanId(e.installment_plan_id)}>
                          Cuotas
                        </button>
                      )}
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
