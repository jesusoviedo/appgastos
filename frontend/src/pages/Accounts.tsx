import { type FormEvent, useState } from "react";
import { api } from "../api";
import Dialog from "../components/Dialog";
import MoneyInput from "../components/MoneyInput";
import { useToast } from "../components/toast";
import { EmptyState, MonthPicker, PageHeader, Status } from "../components/ui";
import { currentMonth, defaultDateFor, useFormat } from "../format";
import { notifyDataChanged, useAsync, useUrlParams } from "../hooks";
import type { Account, AccountInput, AccountKind, TransferInput } from "../types";

const KINDS: { value: AccountKind; label: string }[] = [
  { value: "cash", label: "Efectivo" },
  { value: "bank", label: "Cuenta bancaria" },
  { value: "card", label: "Tarjeta" },
  { value: "other", label: "Otra" },
];
const kindLabel = (kind: AccountKind) => KINDS.find((k) => k.value === kind)?.label ?? kind;

const emptyAccount: AccountInput = { name: "", kind: "bank", color: "#2f6fde", initial_balance: 0 };

export default function Accounts() {
  const fmt = useFormat();
  const notify = useToast();
  const [params, updateParams] = useUrlParams();
  const month = params.get("mes") ?? currentMonth();
  const accounts = useAsync(() => api.accounts(), []);
  const transfers = useAsync(() => api.transfers(month), [month]);

  const [form, setForm] = useState<AccountInput>(emptyAccount);
  const [editing, setEditing] = useState<number | null>(null);
  const [removing, setRemoving] = useState<Account | null>(null);
  const [transfer, setTransfer] = useState<TransferInput>({
    date: defaultDateFor(month),
    amount: 0,
    from_account_id: 0,
    to_account_id: 0,
    description: "",
  });

  const list = accounts.data ?? [];
  const byId = new Map(list.map((a) => [a.id, a]));
  const total = list.reduce((sum, a) => sum + a.balance, 0);

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      if (editing === null) await api.createAccount(form);
      else await api.updateAccount(editing, form);
      notify({ text: editing === null ? "Cuenta creada." : "Cuenta actualizada." });
      setEditing(null);
      setForm(emptyAccount);
      accounts.reload();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  async function submitTransfer(event: FormEvent) {
    event.preventDefault();
    try {
      await api.createTransfer(transfer);
      notify({ text: "Transferencia registrada." });
      setTransfer({ ...transfer, amount: 0, description: "" });
      accounts.reload();
      transfers.reload();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  async function removeTransfer(id: number) {
    const original = transfers.data?.find((t) => t.id === id);
    try {
      await api.deleteTransfer(id);
      accounts.reload();
      transfers.reload();
      notify({
        text: "Se eliminó la transferencia.",
        undo: original
          ? async () => {
              const { id: _, ...data } = original;
              await api.createTransfer(data);
              notifyDataChanged();
            }
          : undefined,
      });
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    }
  }

  function startEdit(account: Account) {
    setEditing(account.id);
    setForm({
      name: account.name,
      kind: account.kind,
      color: account.color,
      initial_balance: account.initial_balance,
    });
  }

  return (
    <>
      <PageHeader title="Cuentas" />
      <p className="muted hint">
        Cuentas, tarjetas y efectivo. El saldo es el saldo inicial más ingresos y transferencias recibidas, menos gastos y
        transferencias enviadas. Lo que está en moneda extranjera cuenta a su cotización guardada.
      </p>

      <form className="card form-grid" onSubmit={submit}>
        <h2 className="span-all">{editing === null ? "Nueva cuenta" : "Editar cuenta"}</h2>
        <label>
          Nombre
          <input required maxLength={60} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </label>
        <label>
          Tipo
          <select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value as AccountKind })}>
            {KINDS.map((k) => (
              <option key={k.value} value={k.value}>{k.label}</option>
            ))}
          </select>
        </label>
        <label>
          Saldo inicial
          <MoneyInput
            value={form.initial_balance}
            onChange={(initial_balance) => setForm({ ...form, initial_balance })}
          />
        </label>
        <label>
          Color
          <input type="color" value={form.color} onChange={(e) => setForm({ ...form, color: e.target.value })} />
        </label>
        <div className="form-actions">
          <button type="submit">{editing === null ? "Crear" : "Guardar cambios"}</button>
          {editing !== null && (
            <button
              type="button"
              className="ghost"
              onClick={() => {
                setEditing(null);
                setForm(emptyAccount);
              }}
            >
              Cancelar
            </button>
          )}
        </div>
      </form>

      <section className="card">
        <Status loading={accounts.loading && !accounts.data} error={accounts.error} />
        {accounts.data && list.length === 0 ? (
          <EmptyState message="Todavía no hay cuentas. Creá una para saber cuánto tenés en cada lugar." />
        ) : (
          <table>
            <thead>
              <tr>
                <th>Cuenta</th>
                <th>Tipo</th>
                <th className="num">Saldo inicial</th>
                <th className="num">Movimientos</th>
                <th className="num">Saldo actual</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {list.map((a) => (
                <tr key={a.id} className={editing === a.id ? "selected" : ""}>
                  <td>
                    <span className="dot" style={{ background: a.color }} /> {a.name}
                  </td>
                  <td>{kindLabel(a.kind)}</td>
                  <td className="num">{fmt.money(a.initial_balance)}</td>
                  <td className="num">{a.usage_count}</td>
                  <td className={`num ${a.balance < 0 ? "negative" : ""}`}>
                    <strong>{fmt.money(a.balance)}</strong>
                  </td>
                  <td className="row-actions">
                    <button type="button" className="ghost" onClick={() => startEdit(a)}>Editar</button>
                    <button type="button" className="ghost danger" onClick={() => setRemoving(a)}>Eliminar</button>
                  </td>
                </tr>
              ))}
            </tbody>
            {list.length > 1 && (
              <tfoot>
                <tr>
                  <td colSpan={4}>Total</td>
                  <td className="num"><strong>{fmt.money(total)}</strong></td>
                  <td />
                </tr>
              </tfoot>
            )}
          </table>
        )}
      </section>

      <form className="card form-grid" onSubmit={submitTransfer}>
        <h2 className="span-all">Transferir entre cuentas</h2>
        <label>
          Desde
          <select
            required
            value={transfer.from_account_id || ""}
            onChange={(e) => setTransfer({ ...transfer, from_account_id: Number(e.target.value) })}
          >
            <option value="" disabled>Elegí una cuenta</option>
            {list.map((a) => (
              <option key={a.id} value={a.id}>{a.name}</option>
            ))}
          </select>
        </label>
        <label>
          Hacia
          <select
            required
            value={transfer.to_account_id || ""}
            onChange={(e) => setTransfer({ ...transfer, to_account_id: Number(e.target.value) })}
          >
            <option value="" disabled>Elegí una cuenta</option>
            {list
              .filter((a) => a.id !== transfer.from_account_id)
              .map((a) => (
                <option key={a.id} value={a.id}>{a.name}</option>
              ))}
          </select>
        </label>
        <label>
          Monto
          <MoneyInput required value={transfer.amount} onChange={(amount) => setTransfer({ ...transfer, amount })} />
        </label>
        <label>
          Fecha
          <input
            required
            type="date"
            value={transfer.date}
            onChange={(e) => setTransfer({ ...transfer, date: e.target.value })}
          />
        </label>
        <label>
          Nota (opcional)
          <input
            maxLength={255}
            value={transfer.description}
            onChange={(e) => setTransfer({ ...transfer, description: e.target.value })}
          />
        </label>
        <div className="form-actions">
          <button type="submit" disabled={list.length < 2}>Transferir</button>
        </div>
      </form>

      <section className="card">
        <div className="toolbar">
          <h2>Transferencias</h2>
          <span className="spacer" />
          <MonthPicker value={month} onChange={(value) => updateParams({ mes: value })} />
        </div>
        {transfers.data && transfers.data.length === 0 ? (
          <EmptyState message={`No hay transferencias en ${fmt.month(month)}.`} />
        ) : (
          <table className="cards">
            <thead>
              <tr>
                <th>Fecha</th>
                <th>Desde</th>
                <th>Hacia</th>
                <th>Nota</th>
                <th className="num">Monto</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {(transfers.data ?? []).map((t) => (
                <tr key={t.id}>
                  <td className="col-date">{fmt.date(t.date)}</td>
                  <td className="col-cat">{byId.get(t.from_account_id)?.name}</td>
                  <td className="col-type">→ {byId.get(t.to_account_id)?.name}</td>
                  <td className="col-title">{t.description || <span className="muted">—</span>}</td>
                  <td className="col-amount num">{fmt.money(t.amount)}</td>
                  <td className="row-actions">
                    <button type="button" className="ghost danger" onClick={() => removeTransfer(t.id)}>
                      Eliminar
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {removing && (
        <RemoveAccountDialog
          account={removing}
          others={list.filter((a) => a.id !== removing.id)}
          onClose={() => setRemoving(null)}
          onDone={() => {
            if (editing === removing.id) {
              setEditing(null);
              setForm(emptyAccount);
            }
            setRemoving(null);
            accounts.reload();
            notifyDataChanged();
          }}
        />
      )}
    </>
  );
}

function RemoveAccountDialog({
  account,
  others,
  onClose,
  onDone,
}: {
  account: Account;
  others: Account[];
  onClose: () => void;
  onDone: () => void;
}) {
  const notify = useToast();
  // "" = dejar sin cuenta; si no, el id de la cuenta que recibe los movimientos.
  const [target, setTarget] = useState("");
  const [busy, setBusy] = useState(false);

  async function confirm() {
    setBusy(true);
    try {
      await api.deleteAccount(
        account.id,
        account.usage_count === 0 ? {} : target ? { reassignTo: Number(target) } : { clear: true },
      );
      notify({ text: `Se eliminó la cuenta "${account.name}".` });
      onDone();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
      setBusy(false);
    }
  }

  return (
    <Dialog title={`Eliminar "${account.name}"`} onClose={onClose}>
      {account.usage_count > 0 ? (
        <>
          <p>Tiene {account.usage_count} movimiento(s). ¿Qué hacemos con ellos?</p>
          <label>
            Pasarlos a
            <select value={target} onChange={(e) => setTarget(e.target.value)}>
              <option value="">Dejarlos sin cuenta</option>
              {others.map((a) => (
                <option key={a.id} value={a.id}>{a.name}</option>
              ))}
            </select>
          </label>
        </>
      ) : (
        <p>No tiene movimientos. Si tiene transferencias, eliminalas primero.</p>
      )}
      <div className="dialog-actions">
        <button type="button" className="ghost" onClick={onClose}>Cancelar</button>
        <button type="button" className="danger-solid" disabled={busy} onClick={confirm}>Eliminar</button>
      </div>
    </Dialog>
  );
}
