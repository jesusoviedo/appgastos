import { type FormEvent, useRef, useState } from "react";
import { api } from "../api";
import { useToast } from "../components/toast";
import { EmptyState, PageHeader, Status } from "../components/ui";
import { notifyDataChanged, useAsync } from "../hooks";
import type { Category } from "../types";

type CategoryForm = Omit<Category, "id">;
const emptyForm: CategoryForm = { name: "", color: "#2f6fde", description: "" };

export default function Categories() {
  const categories = useAsync(() => api.categories(), []);
  const [form, setForm] = useState<CategoryForm>(emptyForm);
  const [editing, setEditing] = useState<number | null>(null);
  const notify = useToast();
  const nameRef = useRef<HTMLInputElement>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const payload = { ...form, description: form.description || null };
    try {
      if (editing === null) await api.createCategory(payload);
      else await api.updateCategory(editing, payload);
      notify({ text: editing === null ? "Categoría creada." : "Categoría actualizada." });
      setEditing(null);
      setForm(emptyForm);
      categories.reload();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  async function remove(category: Category) {
    const { id, ...data } = category;
    try {
      await api.deleteCategory(id);
      if (editing === id) {
        setEditing(null);
        setForm(emptyForm);
      }
      categories.reload();
      notify({
        text: `Se eliminó la categoría "${category.name}".`,
        undo: async () => {
          await api.createCategory(data);
          notifyDataChanged();
        },
      });
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  return (
    <>
      <PageHeader title="Categorías" />
      <form className="card form-grid" onSubmit={submit}>
        <h2 className="span-all">{editing === null ? "Nueva categoría" : "Editar categoría"}</h2>
        <label>
          Nombre
          <input ref={nameRef} required maxLength={60} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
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
        {categories.data?.length === 0 && (
          <EmptyState message="No hay categorías. Necesitás al menos una para cargar gastos.">
            <button type="button" onClick={() => nameRef.current?.focus()}>Crear la primera</button>
          </EmptyState>
        )}
        <table hidden={categories.data?.length === 0}>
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
