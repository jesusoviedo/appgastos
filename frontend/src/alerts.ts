import { useMemo, useSyncExternalStore } from "react";
import { expensesPath, type Formatters } from "./format";
import type { AlertItem } from "./types";

const KEY = "appgastos:dismissed-alerts";
const CHANGED = "appgastos:dismissed-changed";
const MAX_STORED = 300;

function subscribe(onChange: () => void) {
  window.addEventListener("storage", onChange);
  window.addEventListener(CHANGED, onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(CHANGED, onChange);
  };
}

const snapshot = () => localStorage.getItem(KEY) ?? "[]";

function save(ids: string[]) {
  localStorage.setItem(KEY, JSON.stringify(ids.slice(-MAX_STORED)));
  window.dispatchEvent(new Event(CHANGED));
}

/** Alertas que se descartaron con la ×: se recuerdan en este navegador. */
export function useDismissedAlerts() {
  const raw = useSyncExternalStore(subscribe, snapshot);
  const dismissed = useMemo(() => new Set<string>(JSON.parse(raw) as string[]), [raw]);
  return {
    dismissed,
    dismiss: (id: string) => save([...dismissed, id]),
    restore: () => save([]),
  };
}

export interface AlertText {
  title: string;
  detail: string;
  /** Pantalla donde se puede hacer algo al respecto. */
  to: string;
}

const num = (item: AlertItem, key: string) => Number(item.data[key] ?? 0);

/** Arma el mensaje de una alerta con el formato de moneda de la configuración. */
export function alertText(item: AlertItem, period: string, fmt: Formatters): AlertText {
  switch (item.kind) {
    case "budget":
      return {
        title: `Presupuesto de ${item.category}`,
        detail:
          item.severity === "danger"
            ? `Superaste el límite: ${fmt.money(num(item, "spent"))} de ${fmt.money(num(item, "limit"))}.`
            : `Ya usaste el ${Math.round(num(item, "pct"))} % (${fmt.money(num(item, "spent"))} de ${fmt.money(num(item, "limit"))}).`,
        to: `/presupuestos?mes=${period}`,
      };
    case "unusual_category":
      return {
        title: `Gasto inusual en ${item.category}`,
        detail: `Llevás ${fmt.money(num(item, "spent"))} este mes: ${Math.round(num(item, "pct_over"))} % más que lo habitual (unos ${fmt.money(num(item, "typical"))} por mes).`,
        to: expensesPath(period, item.category_id ?? undefined),
      };
    case "unusual_expense": {
      const times = num(item, "typical") > 0 ? num(item, "amount") / num(item, "typical") : 0;
      return {
        title: `Gasto fuera de lo común en ${item.category}`,
        detail: `«${item.data.description}» (${fmt.date(String(item.data.date))}): ${fmt.money(num(item, "amount"))}${times >= 1 ? `, unas ${times.toFixed(1).replace(/\.0$/, "")} veces lo habitual` : ""}.`,
        to: expensesPath(String(item.data.date).slice(0, 7), item.category_id ?? undefined),
      };
    }
    case "debt": {
      const days = num(item, "days");
      const owe = item.data.direction === "owe";
      const when =
        days < 0
          ? `venció hace ${-days} día${days === -1 ? "" : "s"}`
          : days === 0
            ? "vence hoy"
            : `vence en ${days} día${days === 1 ? "" : "s"}`;
      return {
        title: owe ? `Tenés que pagarle a ${item.data.person}` : `${item.data.person} te debe`,
        detail: `Quedan ${fmt.money(num(item, "pending"))} y ${when} (${fmt.date(String(item.data.due_date))}).`,
        to: "/deudas",
      };
    }
    case "goal":
      return {
        title: `La meta «${item.data.name}» se pasó de fecha`,
        detail: `Era para el ${fmt.date(String(item.data.target_date))} y llevás el ${Math.round(num(item, "percent"))} %: faltan ${fmt.money(num(item, "remaining"))}.`,
        to: "/metas",
      };
    case "projection":
      return {
        title:
          item.severity === "danger"
            ? "A este ritmo cerrarías el mes en negativo"
            : "Casi todo el ingreso se iría en gastos",
        detail: `Se estiman gastos de ${fmt.money(num(item, "expected_expense"))} frente a ingresos de ${fmt.money(num(item, "expected_income"))} (balance ${fmt.money(num(item, "expected_balance"))}). Hasta ahora: gastaste ${fmt.money(num(item, "spent"))} y cobraste ${fmt.money(num(item, "income_so_far"))}.`,
        to: "/proyeccion",
      };
  }
}
