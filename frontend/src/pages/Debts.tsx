import { type FormEvent, useState } from "react";
import { api } from "../api";
import { ConfirmDialog, EntryDialog, HistoryDialog } from "../components/LedgerDialogs";
import MoneyInput from "../components/MoneyInput";
import { useToast } from "../components/toast";
import { EmptyState, Kpi, PageHeader, Status } from "../components/ui";
import { currentMonth, defaultDateFor, useFormat } from "../format";
import { notifyDataChanged, useAsync, useUrlParams } from "../hooks";
import type { Debt, DebtInput } from "../types";

const KINDS = [
  { value: "owe", label: "Yo debo" },
  { value: "owed", label: "Me deben" },
] as const;
const FILTERS = [
  { value: "pendientes", label: "Pendientes" },
  { value: "saldadas", label: "Saldadas" },
  { value: "todas", label: "Todas" },
] as const;

const emptyDebt = (): DebtInput => ({
  kind: "owe",
  person: "",
  description: "",
  amount: 0,
  date: defaultDateFor(currentMonth()),
  due_date: null,
});

export default function Debts() {
  const fmt = useFormat();
  const notify = useToast();
  const [params, updateParams] = useUrlParams();
  const filter = (params.get("ver") ?? "pendientes") as (typeof FILTERS)[number]["value"];
  const debts = useAsync(() => api.debts(), []);
  const [form, setForm] = useState<DebtInput>(emptyDebt);
  const [editing, setEditing] = useState<number | null>(null);
  const [paying, setPaying] = useState<Debt | null>(null);
  const [history, setHistory] = useState<Debt | null>(null);
  const [removing, setRemoving] = useState<Debt | null>(null);
  const payments = useAsync(() => (history ? api.debtPayments(history.id) : Promise.resolve([])), [history?.id]);

  const all = debts.data ?? [];
  const list = all.filter((d) => (filter === "todas" ? true : filter === "saldadas" ? d.status === "paid" : d.status !== "paid"));
  const owe = all.filter((d) => d.kind === "owe").reduce((sum, d) => sum + d.pending, 0);
  const owed = all.filter((d) => d.kind === "owed").reduce((sum, d) => sum + d.pending, 0);

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      if (editing === null) await api.createDebt(form);
      else {
        // El tipo no se cambia al editar: los pagos ya registrados dejarían de tener sentido.
        const { kind: _kind, ...changes } = form;
        await api.updateDebt(editing, changes);
      }
      notify({ text: editing === null ? "Deuda registrada." : "Deuda actualizada." });
      setEditing(null);
      setForm(emptyDebt());
      debts.reload();
      notifyDataChanged();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  function startEdit(debt: Debt) {
    setEditing(debt.id);
    setForm({
      kind: debt.kind,
      person: debt.person,
      description: debt.description,
      amount: debt.amount,
      date: debt.date,
      due_date: debt.due_date,
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function statusBadge(debt: Debt) {
    if (debt.status === "paid") return <span className="badge ok">Saldada</span>;
    if (debt.status === "overdue") return <span className="badge dup">Vencida hace {-(debt.days_to_due ?? 0)} d</span>;
    if (debt.days_to_due !== null && debt.days_to_due <= 7)
      return <span className="badge similar">{debt.days_to_due === 0 ? "Vence hoy" : `Vence en ${debt.days_to_due} d`}</span>;
    return debt.due_date ? <span className="muted">Vence el {fmt.date(debt.due_date)}</span> : <span className="muted">Sin vencimiento</span>;
  }

  return (
    <>
      <PageHeader title="Deudas y préstamos" />
      <p className="muted hint">
        Anotá lo que debés y lo que te deben, con sus pagos parciales. Es un seguimiento aparte: los pagos no se cargan como
        gastos ni ingresos. Los vencimientos próximos aparecen como alertas en el Resumen.
      </p>

      <div className="grid kpis">
        <Kpi title="Yo debo (pendiente)" value={fmt.money(owe)} />
        <Kpi title="Me deben (pendiente)" value={fmt.money(owed)} />
      </div>

      <form className="card form-grid" onSubmit={submit}>
        <h2 className="span-all">{editing === null ? "Nueva deuda o préstamo" : "Editar"}</h2>
        <label>
          Tipo
          <select disabled={editing !== null} value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value as Debt["kind"] })}>
            {KINDS.map((k) => (
              <option key={k.value} value={k.value}>{k.label}</option>
            ))}
          </select>
        </label>
        <label>
          {form.kind === "owe" ? "A quién le debo" : "Quién me debe"}
          <input required maxLength={80} value={form.person} onChange={(e) => setForm({ ...form, person: e.target.value })} />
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
          Vencimiento (opcional)
          <input type="date" min={form.date} value={form.due_date ?? ""} onChange={(e) => setForm({ ...form, due_date: e.target.value || null })} />
        </label>
        <label>
          Detalle (opcional)
          <input maxLength={255} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </label>
        <div className="form-actions">
          <button type="submit" disabled={form.amount <= 0}>{editing === null ? "Registrar" : "Guardar cambios"}</button>
          {editing !== null && (
            <button type="button" className="ghost" onClick={() => { setEditing(null); setForm(emptyDebt()); }}>
              Cancelar
            </button>
          )}
        </div>
      </form>

      <section className="card">
        <div className="toolbar">
          <h2>Deudas</h2>
          <span className="spacer" />
          <div className="quick" role="group" aria-label="Filtrar">
            {FILTERS.map((f) => (
              <button
                key={f.value}
                type="button"
                className={filter === f.value ? "" : "ghost"}
                aria-pressed={filter === f.value}
                onClick={() => updateParams({ ver: f.value === "pendientes" ? "" : f.value })}
              >
                {f.label}
              </button>
            ))}
          </div>
        </div>
        <Status loading={debts.loading && !debts.data} error={debts.error} />
        {debts.data && list.length === 0 ? (
          <EmptyState message={all.length === 0 ? "No tenés deudas ni préstamos registrados." : "No hay deudas en esta vista."} />
        ) : (
          <table className="cards">
            <thead>
              <tr>
                <th>Persona</th>
                <th>Tipo</th>
                <th className="num">Monto</th>
                <th className="num">Pagado</th>
                <th className="num">Pendiente</th>
                <th>Estado</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {list.map((d) => (
                <tr key={d.id} className={editing === d.id ? "selected" : ""}>
                  <td className="col-title">
                    <strong>{d.person}</strong>
                    {d.description && <div className="muted">{d.description}</div>}
                  </td>
                  <td className="col-type">{d.kind === "owe" ? "Yo debo" : "Me deben"}</td>
                  <td className="num">{fmt.money(d.amount)}</td>
                  <td className="num">{fmt.money(d.paid)}</td>
                  <td className="col-amount num"><strong>{fmt.money(d.pending)}</strong></td>
                  <td>{statusBadge(d)}</td>
                  <td className="row-actions">
                    {d.status !== "paid" && (
                      <button type="button" onClick={() => setPaying(d)}>{d.kind === "owe" ? "Registrar pago" : "Registrar cobro"}</button>
                    )}
                    <button type="button" className="ghost" onClick={() => setHistory(d)}>Historial</button>
                    <button type="button" className="ghost" onClick={() => startEdit(d)}>Editar</button>
                    <button type="button" className="ghost danger" onClick={() => setRemoving(d)}>Eliminar</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {paying && (
        <EntryDialog
          title={`${paying.kind === "owe" ? "Pago a" : "Cobro de"} ${paying.person}`}
          amountLabel={`Monto (pendiente: ${fmt.money(paying.pending)})`}
          initialAmount={paying.pending}
          initialDate={defaultDateFor(currentMonth())}
          submitLabel="Guardar"
          onSubmit={async (entry) => {
            await api.addDebtPayment(paying.id, entry);
            notify({ text: "Pago registrado." });
            debts.reload();
            notifyDataChanged();
          }}
          onClose={() => setPaying(null)}
        />
      )}
      {history && (
        <HistoryDialog
          title={`Pagos de ${history.person}`}
          rows={payments.data ?? []}
          loading={payments.loading && !payments.data}
          onDelete={async (id) => {
            try {
              await api.deleteDebtPayment(history.id, id);
              payments.reload();
              debts.reload();
              notifyDataChanged();
            } catch (err) {
              notify({ type: "error", text: (err as Error).message });
            }
          }}
          onClose={() => setHistory(null)}
        />
      )}
      {removing && (
        <ConfirmDialog
          title={`Eliminar la deuda con ${removing.person}`}
          message="Se borra la deuda y todos sus pagos registrados."
          onConfirm={async () => {
            try {
              await api.deleteDebt(removing.id);
              if (editing === removing.id) {
                setEditing(null);
                setForm(emptyDebt());
              }
              notify({ text: "Se eliminó la deuda." });
              debts.reload();
              notifyDataChanged();
            } catch (err) {
              notify({ type: "error", text: (err as Error).message });
            }
            setRemoving(null);
          }}
          onClose={() => setRemoving(null)}
        />
      )}
    </>
  );
}
