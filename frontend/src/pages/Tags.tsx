import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useToast } from "../components/toast";
import { EmptyState, PageHeader, Status } from "../components/ui";
import { tagPath, useFormat } from "../format";
import { notifyDataChanged, useAsync } from "../hooks";

export default function Tags() {
  const fmt = useFormat();
  const notify = useToast();
  const tags = useAsync(() => api.tags(), []);
  const [renaming, setRenaming] = useState<{ id: number; name: string } | null>(null);
  const list = tags.data ?? [];

  async function rename() {
    if (!renaming) return;
    try {
      await api.renameTag(renaming.id, renaming.name);
      notify({ text: "Etiqueta renombrada." });
      setRenaming(null);
      notifyDataChanged();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  async function remove(id: number, name: string) {
    try {
      await api.deleteTag(id);
      notify({ text: `Se eliminó la etiqueta "${name}". Los gastos se conservan.` });
      notifyDataChanged();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  return (
    <>
      <PageHeader title="Etiquetas" />
      <p className="muted hint">
        Las etiquetas agrupan gastos de distintas categorías, por ejemplo un viaje o una mudanza. Se agregan al cargar un
        gasto.
      </p>
      <section className="card">
        <Status loading={tags.loading && !tags.data} error={tags.error} />
        {tags.data && list.length === 0 ? (
          <EmptyState message="Todavía no hay etiquetas. Agregalas desde el formulario de un gasto.">
            <Link className="button" to="/gastos">Ir a Gastos</Link>
          </EmptyState>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Etiqueta</th>
                <th className="num">Gastos</th>
                <th>Desde</th>
                <th>Hasta</th>
                <th className="num">Total</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {list.map((t) => (
                <tr key={t.id}>
                  <td>
                    {renaming?.id === t.id ? (
                      <input
                        autoFocus
                        aria-label="Nuevo nombre"
                        maxLength={40}
                        value={renaming.name}
                        onChange={(e) => setRenaming({ id: t.id, name: e.target.value })}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") rename();
                          if (e.key === "Escape") setRenaming(null);
                        }}
                      />
                    ) : (
                      <Link to={tagPath(t.id)}>{t.name}</Link>
                    )}
                  </td>
                  <td className="num">{t.expense_count}</td>
                  <td>{t.first_date ? fmt.date(t.first_date) : "—"}</td>
                  <td>{t.last_date ? fmt.date(t.last_date) : "—"}</td>
                  <td className="num"><strong>{fmt.money(t.total)}</strong></td>
                  <td className="row-actions">
                    {renaming?.id === t.id ? (
                      <>
                        <button type="button" onClick={rename}>Guardar</button>
                        <button type="button" className="ghost" onClick={() => setRenaming(null)}>Cancelar</button>
                      </>
                    ) : (
                      <>
                        <button type="button" className="ghost" onClick={() => setRenaming({ id: t.id, name: t.name })}>
                          Renombrar
                        </button>
                        <button type="button" className="ghost danger" onClick={() => remove(t.id, t.name)}>
                          Eliminar
                        </button>
                      </>
                    )}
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
