import { type FormEvent, useRef, useState } from "react";
import { api } from "../api";
import Dialog from "../components/Dialog";
import { useToast } from "../components/toast";
import { EmptyState, PageHeader, Status } from "../components/ui";
import { notifyDataChanged, useAsync, useUrlParams } from "../hooks";
import type { Category } from "../types";

type CategoryForm = Omit<Category, "id">;
const emptyForm: CategoryForm = { name: "", color: "#2f6fde", description: "" };

type Kind = "expense" | "income";

const TEXTS = {
  expense: { singular: "gasto", plural: "gastos", column: "Gastos" },
  income: { singular: "ingreso", plural: "ingresos", column: "Ingresos" },
};

/** Las categorías de gastos y las de ingresos tienen la misma forma pero viven en tablas distintas. */
const endpoints = {
  expense: {
    list: api.categories,
    create: api.createCategory,
    update: api.updateCategory,
  },
  income: {
    list: api.incomeCategories,
    create: api.createIncomeCategory,
    update: api.updateIncomeCategory,
  },
};

export default function Categories() {
  const [params, updateParams] = useUrlParams();
  const kind: Kind = params.get("tipo") === "ingresos" ? "income" : "expense";
  const texts = TEXTS[kind];
  const categories = useAsync(() => endpoints[kind].list(), [kind]);
  const [form, setForm] = useState<CategoryForm>(emptyForm);
  const [editing, setEditing] = useState<number | null>(null);
  const [removing, setRemoving] = useState<Category | null>(null);
  const notify = useToast();
  const nameRef = useRef<HTMLInputElement>(null);

  function changeKind(next: Kind) {
    setEditing(null);
    setForm(emptyForm);
    updateParams({ tipo: next === "income" ? "ingresos" : "" }, { replace: true });
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const payload = { ...form, description: form.description || null };
    try {
      if (editing === null) await endpoints[kind].create(payload);
      else await endpoints[kind].update(editing, payload);
      notify({ text: editing === null ? "Categoría creada." : "Categoría actualizada." });
      setEditing(null);
      setForm(emptyForm);
      categories.reload();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  async function remove(category: Category) {
    // Con movimientos hay que decidir adónde van; sin ellos se elimina directo y se puede deshacer.
    if (category.usage_count) {
      setRemoving(category);
      return;
    }
    const { id, usage_count: _, ...data } = category;
    try {
      await (kind === "expense" ? api.deleteCategory(id) : api.deleteIncomeCategory(id));
      if (editing === id) {
        setEditing(null);
        setForm(emptyForm);
      }
      categories.reload();
      notify({
        text: `Se eliminó la categoría "${category.name}".`,
        undo: async () => {
          await endpoints[kind].create(data);
          notifyDataChanged();
        },
      });
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  const list = categories.data ?? [];

  return (
    <>
      <PageHeader title="Categorías" />
      <div className="tabs" role="tablist">
        {(["expense", "income"] as const).map((value) => (
          <button
            key={value}
            type="button"
            role="tab"
            aria-selected={kind === value}
            className={kind === value ? "tab active" : "tab"}
            onClick={() => changeKind(value)}
          >
            {value === "expense" ? "De gastos" : "De ingresos"}
          </button>
        ))}
      </div>
      {removing && (
        <ReassignDialog
          kind={kind}
          category={removing}
          others={list.filter((c) => c.id !== removing.id)}
          onClose={() => setRemoving(null)}
          onDone={() => {
            setRemoving(null);
            if (editing === removing.id) {
              setEditing(null);
              setForm(emptyForm);
            }
            categories.reload();
          }}
        />
      )}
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
          <EmptyState
            message={
              kind === "expense"
                ? "No hay categorías. Necesitás al menos una para cargar gastos."
                : "No hay categorías de ingresos. Son opcionales: podés cargar ingresos sin categoría."
            }
          >
            <button type="button" onClick={() => nameRef.current?.focus()}>Crear la primera</button>
          </EmptyState>
        )}
        <table className="cards" hidden={categories.data?.length === 0}>
          <thead>
            <tr>
              <th>Categoría</th>
              <th>Descripción</th>
              <th className="num">{texts.column}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {list.map((c) => (
              <tr key={c.id} className={editing === c.id ? "selected" : ""}>
                <td className="col-title"><span className="dot" style={{ background: c.color }} /> {c.name}</td>
                <td className="col-cat muted">{c.description}</td>
                <td className="col-amount num">{c.usage_count ?? 0}</td>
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

interface ReassignProps {
  kind: Kind;
  category: Category;
  others: Category[];
  onClose: () => void;
  onDone: () => void;
}

/** Pregunta adónde mover los movimientos de una categoría antes de eliminarla. */
function ReassignDialog({ kind, category, others, onClose, onDone }: ReassignProps) {
  const notify = useToast();
  const texts = TEXTS[kind];
  const count = category.usage_count ?? 0;
  // En ingresos la categoría es opcional, así que "dejar sin categoría" es un destino válido.
  const canClear = kind === "income";
  const [target, setTarget] = useState<string>(others[0] ? String(others[0].id) : canClear ? "" : "");
  const [saving, setSaving] = useState(false);
  const targetName = others.find((c) => String(c.id) === target)?.name ?? "sin categoría";
  const ready = others.length > 0 || canClear;

  async function confirm() {
    setSaving(true);
    try {
      if (kind === "expense") await api.deleteCategory(category.id, Number(target));
      else await api.deleteIncomeCategory(category.id, target ? { reassignTo: Number(target) } : { clear: true });
      notify({
        text: `Se movieron ${count} ${texts.singular}(s) a "${targetName}" y se eliminó "${category.name}".`,
      });
      notifyDataChanged();
      onDone();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
      setSaving(false);
    }
  }

  return (
    <Dialog title={`Eliminar "${category.name}"`} onClose={onClose}>
      <p>
        Tiene <strong>{count}</strong> {texts.singular}(s). Elegí adónde moverlos antes de eliminarla:
      </p>
      {ready ? (
        <label>
          Mover a
          <select value={target} onChange={(e) => setTarget(e.target.value)}>
            {others.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
            {canClear && <option value="">Sin categoría</option>}
          </select>
        </label>
      ) : (
        <div className="alert error">No hay otra categoría de destino. Creá una antes de eliminar esta.</div>
      )}
      <div className="dialog-actions">
        <button type="button" className="ghost" onClick={onClose}>Cancelar</button>
        <button type="button" className="danger-solid" disabled={!ready || saving} onClick={confirm}>
          Mover y eliminar
        </button>
      </div>
    </Dialog>
  );
}
