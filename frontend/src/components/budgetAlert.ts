import { api } from "../api";
import type { BudgetItem, BudgetStatus } from "../types";

const RANK = { ok: 0, warning: 1, over: 2 } as const;

/** Estado de los presupuestos de un mes, o null si no se pudo cargar (no debe frenar un guardado). */
export async function loadBudgets(month: string): Promise<BudgetStatus | null> {
  try {
    return await api.budgets(month);
  } catch {
    return null;
  }
}

/** Mensaje si el gasto recién guardado hizo que su categoría cruzara el 80 % o el 100 %. */
export function budgetCrossing(
  before: BudgetStatus | null,
  after: BudgetStatus | null,
  categoryId: number,
  money: (value: number) => string,
): string | null {
  const now = after?.items.find((i) => i.category_id === categoryId);
  if (!now || now.level === "ok") return null;
  const previous: BudgetItem | undefined = before?.items.find((i) => i.category_id === categoryId);
  if (previous && RANK[previous.level] >= RANK[now.level]) return null;
  return now.level === "over"
    ? `Superaste el presupuesto de ${now.name}: ${money(now.spent)} de ${money(now.limit)}.`
    : `Ya usaste el ${Math.round(now.pct)} % del presupuesto de ${now.name} (${money(now.spent)} de ${money(now.limit)}).`;
}
