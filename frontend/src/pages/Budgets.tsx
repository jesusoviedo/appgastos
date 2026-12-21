import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import BudgetBar from "../components/BudgetBar";
import MoneyInput from "../components/MoneyInput";
import { useToast } from "../components/toast";
import { EmptyState, Kpi, MonthPicker, PageHeader, Status } from "../components/ui";
import { currentMonth, expensesPath, useFormat } from "../format";
import { notifyDataChanged, useAsync, useUrlParams } from "../hooks";

/** Límite mensual por categoría: el mismo monto rige todos los meses hasta que se cambie. */
export default function Budgets() {
  const fmt = useFormat();
  const notify = useToast();
  const [params, updateParams] = useUrlParams();
  const month = params.get("mes") ?? currentMonth();
  const categories = useAsync(() => api.categories(), []);
  const status = useAsync(() => api.budgets(month), [month]);
  // Montos que se están editando, por categoría; lo que no está acá muestra el valor guardado.
  const [drafts, setDrafts] = useState<Record<number, number>>({});
  const [saving, setSaving] = useState<number | null>(null);

  const s = status.data;
  const itemByCategory = new Map((s?.items ?? []).map((i) => [i.category_id, i]));
  const limitOf = (id: number) => drafts[id] ?? itemByCategory.get(id)?.limit ?? 0;

  async function save(categoryId: number, name: string) {
    setSaving(categoryId);
    try {
      const amount = limitOf(categoryId);
      if (amount > 0) await api.setBudget(categoryId, amount);
      else await api.deleteBudget(categoryId);
      setDrafts(({ [categoryId]: _, ...rest }) => rest);
      notify({ text: amount > 0 ? `Presupuesto de ${name} guardado.` : `Se quitó el presupuesto de ${name}.` });
      notifyDataChanged();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    } finally {
      setSaving(null);
    }
  }

  return (
    <>
      <PageHeader title="Presupuestos">
        <MonthPicker value={month} onChange={(value) => updateParams({ mes: value })} />
      </PageHeader>
      <p className="muted hint">
        Poné un límite mensual a cada categoría: se avisa al llegar al 80 % y al 100 %. Los límites valen para todos los
        meses; acá se ve cuánto se gastó en el mes elegido.
      </p>
      <Status loading={(status.loading && !s) || (categories.loading && !categories.data)} error={status.error ?? categories.error} />
      {s && (
        <div className="grid kpis">
          <Kpi title="Presupuestado" value={fmt.money(s.total_limit)} />
          <Kpi title="Gastado en esas categorías" value={fmt.money(s.total_spent)}>
            <span className={s.total_spent > s.total_limit ? "negative" : "muted"}>
              {s.total_spent <= s.total_limit
                ? `Quedan ${fmt.money(s.total_limit - s.total_spent)}`
                : `Te pasaste por ${fmt.money(s.total_spent - s.total_limit)}`}
            </span>
          </Kpi>
          <Kpi title="Gastado sin presupuesto" value={fmt.money(s.unbudgeted_spent)} />
        </div>
      )}
      <section className="card">
        {categories.data && categories.data.length === 0 ? (
          <EmptyState message="Primero creá categorías de gastos.">
            <Link className="button" to="/categorias">Ir a Categorías</Link>
          </EmptyState>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Categoría</th>
                <th>Límite mensual</th>
                <th className="wide-col">Avance de {fmt.month(month)}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {(categories.data ?? []).map((c) => {
                const item = itemByCategory.get(c.id);
                const dirty = limitOf(c.id) !== (item?.limit ?? 0);
                return (
                  <tr key={c.id}>
                    <td>
                      <span className="dot" style={{ background: c.color }} />
                      <Link to={expensesPath(month, c.id)}>{c.name}</Link>
                    </td>
                    <td>
                      <MoneyInput
                        aria-label={`Límite mensual de ${c.name}`}
                        placeholder="Sin límite"
                        value={limitOf(c.id)}
                        onChange={(value) => setDrafts({ ...drafts, [c.id]: value })}
                        onKeyDown={(e) => e.key === "Enter" && dirty && save(c.id, c.name)}
                      />
                    </td>
                    <td className="wide-col">
                      {item ? <BudgetBar item={item} /> : <span className="muted">Sin presupuesto</span>}
                    </td>
                    <td className="row-actions">
                      <button type="button" disabled={!dirty || saving === c.id} onClick={() => save(c.id, c.name)}>
                        Guardar
                      </button>
                      {item && (
                        <button
                          type="button"
                          className="ghost danger"
                          disabled={saving === c.id}
                          onClick={() => {
                            setDrafts({ ...drafts, [c.id]: 0 });
                            // El borrado se confirma al instante: no hay datos que perder.
                            api
                              .deleteBudget(c.id)
                              .then(() => {
                                setDrafts(({ [c.id]: _, ...rest }) => rest);
                                notify({
                                  text: `Se quitó el presupuesto de ${c.name}.`,
                                  undo: async () => {
                                    await api.setBudget(c.id, item.limit);
                                    notifyDataChanged();
                                  },
                                });
                                notifyDataChanged();
                              })
                              .catch((err: Error) => notify({ type: "error", text: err.message }));
                          }}
                        >
                          Quitar
                        </button>
                      )}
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
