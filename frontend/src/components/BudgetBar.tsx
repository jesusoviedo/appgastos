import { useFormat } from "../format";
import type { BudgetItem } from "../types";

const LEVEL_TEXT = { ok: "Dentro del presupuesto", warning: "Cerca del límite", over: "Presupuesto superado" };

/** Barra de avance de un presupuesto: verde hasta 80 %, ámbar hasta 100 % y roja si se pasó. */
export default function BudgetBar({ item }: { item: BudgetItem }) {
  const fmt = useFormat();
  return (
    <div className={`budget-bar ${item.level}`}>
      <div
        className="budget-track"
        role="progressbar"
        aria-label={`${item.name}: ${LEVEL_TEXT[item.level]}`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.min(100, Math.round(item.pct))}
      >
        <div className="budget-fill" style={{ width: `${Math.min(100, item.pct)}%` }} />
      </div>
      <div className="budget-meta">
        <span>
          {fmt.money(item.spent)} de {fmt.money(item.limit)} · {Math.round(item.pct)} %
        </span>
        <span className={item.remaining < 0 ? "negative" : "muted"}>
          {item.remaining >= 0 ? `Quedan ${fmt.money(item.remaining)}` : `Te pasaste por ${fmt.money(-item.remaining)}`}
        </span>
      </div>
    </div>
  );
}
