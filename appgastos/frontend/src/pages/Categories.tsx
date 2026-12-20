import { type FormEvent, useState } from "react";
import { api } from "../api";
import { PageHeader, Status } from "../components/ui";
import { useAsync } from "../hooks";
import type { Category } from "../types";

type CategoryForm = Omit<Category, "id">;
const emptyForm: CategoryForm = { name: "", color: "#2f6fde", description: "" };

export default function Categories() {
  const categories = useAsync(() => api.categories(), []);
  const [form, setForm] = useState<CategoryForm>(emptyForm);
  const [editing, setEditing] = useState<number | null>(null);
  const [message, setMessage] = useState<{ type: "error" | "info"; text: string } | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const payload = { ...form, description: form.description || null };
    try {
      if (editing === null) await api.createCategory(payload);
      else await api.updateCategory(editing, payload);
      setMessage({ type: "info", text: editing === null ? "Categoría creada." : "Categoría actualizada." });
      setEditing(null);
      setForm(emptyForm);
      categories.reload();
    } catch (err) {
      setMessage({ type: "error", text: (err as Error).message });
    }
  }

  async function remove(category: Category) {
    if (!window.confirm(`¿Eliminar la categoría "${category.name}"?`)) return;
    try {
      await api.deleteCategory(category.id);
      categories.reload();
    } catch (err) {
      setMessage({ type: "error", text: (err as Error).message });
    }
  }

  return (
    <>
      <PageHeader title="Categorías" />
      {message && (
        <div className={`alert ${message.type}`} onClick={() => setMessage(null)}>
          {message.text}
        </div>
      )}
      <form className="card form-grid" onSubmit={submit}>
        <h2 className="span-all">{editing === null ? "Nueva categoría" : "Editar categoría"}</h2>
        <label>
          Nombre
          <input required maxLength={60} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </label>
        <label>
          Color
          <input type="color" value={form.color} onChange={(e) => setForm({ ...form, color: e.target.value })} />
        </label>
        <label className="span-2">
          Descripción
          <input
            maxLength={255}
            value={form.description ?? ""}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
          />
        </label>
        <div className="form-actions">
          <button type="submit">{editing === null ? "Crear" : "Guardar cambios"}</button>
          {editing !== null && (
            <button
              type="button"
              className="ghost"
              onClick={() => {
                setEditing(null);
                setForm(emptyForm);
              }}
            >
              Cancelar
            </button>
          )}
        </div>
      </form>
      <section className="card">
        <Status loading={categories.loading && !categories.data} error={categories.error} />
        <table>
          <thead>
            <tr>
              <th>Categoría</th>
              <th>Descripción</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(categories.data ?? []).map((c) => (
              <tr key={c.id} className={editing === c.id ? "selected" : ""}>
                <td><span className="dot" style={{ background: c.color }} /> {c.name}</td>
                <td className="muted">{c.description}</td>
                <td className="row-actions">
                  <button
                    type="button"
                    className="ghost"
                    onClick={() => {
                      setEditing(c.id);
                      setForm({ name: c.name, color: c.color, description: c.description ?? "" });
                    }}
                  >
                    Editar
                  </button>
                  <button type="button" className="ghost danger" onClick={() => remove(c)}>Eliminar</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
