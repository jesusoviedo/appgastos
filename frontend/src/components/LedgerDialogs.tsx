/** Diálogos para metas y deudas: registrar un aporte o pago, y ver su historial. */
import { type FormEvent, useState } from "react";
import { useFormat } from "../format";
import type { GoalContribution, LedgerEntryInput } from "../types";
import Dialog from "./Dialog";
import MoneyInput from "./MoneyInput";
import { useToast } from "./toast";

export function EntryDialog({
  title,
  amountLabel,
  initialAmount,
  initialDate,
  allowWithdraw = false,
  submitLabel,
  onSubmit,
  onClose,
}: {
  title: string;
  amountLabel: string;
  initialAmount: number;
  initialDate: string;
  /** Permite elegir «Retirar» (el monto se envía en negativo). */
  allowWithdraw?: boolean;
  submitLabel: string;
  onSubmit: (entry: LedgerEntryInput) => Promise<void>;
  onClose: () => void;
}) {
  const notify = useToast();
  const [amount, setAmount] = useState(initialAmount);
  const [date, setDate] = useState(initialDate);
  const [note, setNote] = useState("");
  const [withdraw, setWithdraw] = useState(false);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await onSubmit({ date, amount: withdraw ? -amount : amount, note });
      onClose();
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
      setBusy(false);
    }
  }

  return (
    <Dialog title={title} onClose={onClose}>
      <form className="dialog-form" onSubmit={submit}>
        {allowWithdraw && (
          <label className="checkbox">
            <input type="checkbox" checked={withdraw} onChange={(e) => setWithdraw(e.target.checked)} />
            Es un retiro (saco plata de la meta)
          </label>
        )}
        <label>
          {amountLabel}
          <MoneyInput required autoFocus value={amount} onChange={setAmount} />
        </label>
        <label>
          Fecha
          <input required type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        </label>
        <label>
          Nota (opcional)
          <input maxLength={255} value={note} onChange={(e) => setNote(e.target.value)} />
        </label>
        <div className="dialog-actions">
          <button type="button" className="ghost" onClick={onClose}>Cancelar</button>
          <button type="submit" disabled={busy || amount <= 0}>{submitLabel}</button>
        </div>
      </form>
    </Dialog>
  );
}

export function HistoryDialog({
  title,
  rows,
  loading,
  onDelete,
  onClose,
}: {
  title: string;
  rows: GoalContribution[];
  loading: boolean;
  onDelete: (id: number) => void;
  onClose: () => void;
}) {
  const fmt = useFormat();
  return (
    <Dialog title={title} onClose={onClose}>
      {loading ? (
        <p className="muted">Cargando…</p>
      ) : rows.length === 0 ? (
        <p className="muted">Todavía no hay movimientos.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Fecha</th>
              <th>Nota</th>
              <th className="num">Monto</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td>{fmt.date(row.date)}</td>
                <td>{row.note || <span className="muted">—</span>}</td>
                <td className={`num ${row.amount < 0 ? "negative" : ""}`}>{fmt.money(row.amount)}</td>
                <td className="row-actions">
                  <button type="button" className="ghost danger" onClick={() => onDelete(row.id)}>Eliminar</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <div className="dialog-actions">
        <button type="button" onClick={onClose}>Cerrar</button>
      </div>
    </Dialog>
  );
}

export function ConfirmDialog({
  title,
  message,
  confirmLabel = "Eliminar",
  onConfirm,
  onClose,
}: {
  title: string;
  message: string;
  confirmLabel?: string;
  onConfirm: () => Promise<void>;
  onClose: () => void;
}) {
  const [busy, setBusy] = useState(false);
  return (
    <Dialog title={title} onClose={onClose}>
      <p>{message}</p>
      <div className="dialog-actions">
        <button type="button" className="ghost" onClick={onClose}>Cancelar</button>
        <button
          type="button"
          className="danger-solid"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            await onConfirm();
          }}
        >
          {confirmLabel}
        </button>
      </div>
    </Dialog>
  );
}
