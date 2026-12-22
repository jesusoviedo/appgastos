import { type FormEvent, useState } from "react";
import { api } from "../api";
import { ConfirmDialog, EntryDialog, HistoryDialog } from "../components/LedgerDialogs";
import MoneyInput from "../components/MoneyInput";
import { useToast } from "../components/toast";
import { EmptyState, PageHeader, Status } from "../components/ui";
import { currentMonth, defaultDateFor, useFormat } from "../format";
import { notifyDataChanged, useAsync } from "../hooks";
import type { Goal, GoalInput } from "../types";

const emptyGoal: GoalInput = { name: "", target_amount: 0, target_date: null, color: "#3ba272" };

/** Barra de avance: verde al ir bien, roja si la fecha ya pasó sin llegar. */
function GoalBar({ goal }: { goal: Goal }) {
  const pct = Math.max(0, Math.min(100, goal.percent));
  return (
    <div className={`budget-bar ${goal.status === "late" ? "over" : ""}`}>
      <div
        className="budget-track"
        role="progressbar"
        aria-label={`${goal.name}: ${Math.round(goal.percent)} %`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(pct)}
      >
        <div className="budget-fill" style={{ width: `${pct}%`, background: goal.status === "late" ? undefined : goal.color }} />
      </div>
    </div>
  );
}

export default function Goals() {
  const fmt = useFormat();
  const notify = useToast();
  const goals = useAsync(() => api.goals(), []);
  const [form, setForm] = useState<GoalInput>(emptyGoal);
  const [editing, setEditing] = useState<number | null>(null);
  const [adding, setAdding] = useState<Goal | null>(null);
  const [history, setHistory] = useState<Goal | null>(null);
  const [removing, setRemoving] = useState<Goal | null>(null);
  const contributions = useAsync(() => (history ? api.goalContributions(history.id) : Promise.resolve([])), [history?.id]);

  const list = goals.data ?? [];
  const totalSaved = list.reduce((sum, g) => sum + g.saved, 0);

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      if (editing === null) await api.createGoal(form);
      else await api.updateGoal(editing, form);
      notify({ text: editing === null ? "Meta creada." : "Meta actualizada." });
      setEditing(null);
      setForm(emptyGoal);
      goals.reload();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  function startEdit(goal: Goal) {
    setEditing(goal.id);
    setForm({ name: goal.name, target_amount: goal.target_amount, target_date: goal.target_date, color: goal.color });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function summary(goal: Goal): string {
    if (goal.status === "done") return "¡Meta cumplida!";
    if (goal.status === "late") return `Pasó la fecha (${fmt.date(goal.target_date!)}) y faltan ${fmt.money(goal.remaining)}.`;
    if (goal.target_date && goal.monthly_needed !== null) {
      const months = goal.months_left ?? 1;
      return `Para el ${fmt.date(goal.target_date)}: unos ${fmt.money(goal.monthly_needed)} por mes durante ${months} ${months === 1 ? "mes" : "meses"}.`;
    }
    return `Faltan ${fmt.money(goal.remaining)}.`;
  }

  return (
    <>
      <PageHeader title="Metas de ahorro" />
      <p className="muted hint">
        Elegí cuánto querés juntar (y, si querés, para cuándo) y andá registrando lo que apartás. Los aportes son un
        seguimiento aparte: no cambian tus gastos, ingresos ni saldos de cuentas.
      </p>

      <form className="card form-grid" onSubmit={submit}>
        <h2 className="span-all">{editing === null ? "Nueva meta" : "Editar meta"}</h2>
        <label>
          Nombre
          <input required maxLength={80} placeholder="Viaje, notebook, fondo de emergencia…" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </label>
        <label>
          Monto a juntar
          <MoneyInput required value={form.target_amount} onChange={(target_amount) => setForm({ ...form, target_amount })} />
        </label>
        <label>
          Fecha objetivo (opcional)
          <input type="date" value={form.target_date ?? ""} onChange={(e) => setForm({ ...form, target_date: e.target.value || null })} />
        </label>
        <label>
          Color
          <input type="color" value={form.color} onChange={(e) => setForm({ ...form, color: e.target.value })} />
        </label>
        <div className="form-actions">
          <button type="submit" disabled={form.target_amount <= 0}>{editing === null ? "Crear" : "Guardar cambios"}</button>
          {editing !== null && (
            <button type="button" className="ghost" onClick={() => { setEditing(null); setForm(emptyGoal); }}>
              Cancelar
            </button>
          )}
        </div>
      </form>

      <Status loading={goals.loading && !goals.data} error={goals.error} />
      {goals.data && list.length === 0 ? (
        <section className="card">
          <EmptyState message="Todavía no tenés metas. Creá la primera arriba." />
        </section>
      ) : (
        <>
          {list.length > 1 && <p className="muted">Ahorrado en total: <strong>{fmt.money(totalSaved)}</strong></p>}
          <div className="goal-list">
            {list.map((goal) => (
              <section key={goal.id} className={`card goal ${editing === goal.id ? "selected" : ""}`}>
                <div className="goal-head">
                  <h3><span className="dot" style={{ background: goal.color }} />{goal.name}</h3>
                  <span className="goal-pct">{Math.round(goal.percent)} %</span>
                </div>
                <GoalBar goal={goal} />
                <div className="budget-meta">
                  <span>{fmt.money(goal.saved)} de {fmt.money(goal.target_amount)}</span>
                  <span className={goal.status === "late" ? "negative" : "muted"}>{summary(goal)}</span>
                </div>
                <div className="row-actions goal-actions">
                  <button type="button" onClick={() => setAdding(goal)}>Aportar o retirar</button>
                  <button type="button" className="ghost" onClick={() => setHistory(goal)}>Historial</button>
                  <button type="button" className="ghost" onClick={() => startEdit(goal)}>Editar</button>
                  <button type="button" className="ghost danger" onClick={() => setRemoving(goal)}>Eliminar</button>
                </div>
              </section>
            ))}
          </div>
        </>
      )}

      {adding && (
        <EntryDialog
          title={`Aportar a «${adding.name}»`}
          amountLabel="Monto"
          initialAmount={adding.monthly_needed ?? 0}
          initialDate={defaultDateFor(currentMonth())}
          allowWithdraw
          submitLabel="Guardar"
          onSubmit={async (entry) => {
            await api.addGoalContribution(adding.id, entry);
            notify({ text: entry.amount < 0 ? "Retiro registrado." : "Aporte registrado." });
            goals.reload();
          }}
          onClose={() => setAdding(null)}
        />
      )}
      {history && (
        <HistoryDialog
          title={`Historial de «${history.name}»`}
          rows={contributions.data ?? []}
          loading={contributions.loading && !contributions.data}
          onDelete={async (id) => {
            try {
              await api.deleteGoalContribution(history.id, id);
              contributions.reload();
              goals.reload();
            } catch (err) {
              notify({ type: "error", text: (err as Error).message });
            }
          }}
          onClose={() => setHistory(null)}
        />
      )}
      {removing && (
        <ConfirmDialog
          title={`Eliminar «${removing.name}»`}
          message={`Se borra la meta y su historial de ${fmt.money(removing.saved)} ahorrados. Esto no cambia tus gastos ni cuentas.`}
          onConfirm={async () => {
            try {
              await api.deleteGoal(removing.id);
              if (editing === removing.id) {
                setEditing(null);
                setForm(emptyGoal);
              }
              notify({ text: `Se eliminó la meta «${removing.name}».` });
              goals.reload();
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
