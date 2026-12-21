import { createContext, useContext } from "react";
import type { AppConfig } from "./types";

export const DEFAULT_CONFIG: AppConfig = {
  currency_code: "PYG",
  currency_decimals: 0,
  locale: "es-PY",
  extra_currencies: [],
};

export const ConfigContext = createContext<AppConfig>(DEFAULT_CONFIG);

export interface Formatters {
  money: (value: number) => string;
  /** Monto en una moneda dada; `null` es la principal. */
  moneyIn: (value: number, currency: string | null) => string;
  compact: (value: number) => string;
  pct: (value: number | null | undefined) => string;
  month: (period: string) => string;
  monthShort: (period: string) => string;
  date: (iso: string) => string;
}

export function makeFormatters(config: AppConfig): Formatters {
  const { locale, currency_code: currency, currency_decimals: decimals } = config;
  const money = new Intl.NumberFormat(locale, {
    style: "currency",
    currency,
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  const compact = new Intl.NumberFormat(locale, { notation: "compact", maximumFractionDigits: 1 });
  const monthLong = new Intl.DateTimeFormat(locale, { month: "long", year: "numeric" });
  const monthShort = new Intl.DateTimeFormat(locale, { month: "short", year: "2-digit" });
  const dateFmt = new Intl.DateTimeFormat(locale, { day: "2-digit", month: "2-digit", year: "numeric" });
  const toDate = (period: string) => {
    const [y, m] = period.split("-").map(Number);
    return new Date(y, m - 1, 1);
  };
  const foreign = new Map<string, Intl.NumberFormat>();
  const moneyIn = (value: number, code: string | null) => {
    if (!code || code === currency) return money.format(value);
    if (!foreign.has(code)) foreign.set(code, new Intl.NumberFormat(locale, { style: "currency", currency: code }));
    return foreign.get(code)!.format(value);
  };
  return {
    money: (v) => money.format(v),
    moneyIn,
    compact: (v) => compact.format(v),
    pct: (v) => (v === null || v === undefined ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(1)} %`),
    month: (p) => {
      const text = monthLong.format(toDate(p));
      return text.charAt(0).toUpperCase() + text.slice(1);
    },
    monthShort: (p) => monthShort.format(toDate(p)),
    date: (iso) => {
      const [y, m, d] = iso.split("-").map(Number);
      return dateFmt.format(new Date(y, m - 1, d));
    },
  };
}

export function useFormat(): Formatters {
  return makeFormatters(useContext(ConfigContext));
}

export interface Separators {
  group: string;
  decimal: string;
}

/** La base guarda NUMERIC(14, 2): como máximo 12 dígitos enteros. */
const MAX_INTEGER_DIGITS = 12;

export function amountSeparators(locale: string): Separators {
  const parts = new Intl.NumberFormat(locale).formatToParts(1234567.5);
  return {
    group: parts.find((p) => p.type === "group")?.value ?? ".",
    decimal: parts.find((p) => p.type === "decimal")?.value ?? ",",
  };
}

/** Deja solo dígitos (y el separador decimal, si la moneda lo usa) y agrupa los miles. */
export function formatAmountText(raw: string, { group, decimal }: Separators, decimals: number): string {
  const [head, ...tail] = decimals > 0 ? raw.split(decimal) : [raw];
  const integer = head.replace(/\D/g, "").replace(/^0+(?=\d)/, "").slice(0, MAX_INTEGER_DIGITS);
  const grouped = integer.replace(/\B(?=(\d{3})+(?!\d))/g, group);
  if (tail.length === 0) return grouped;
  return `${grouped || "0"}${decimal}${tail.join("").replace(/\D/g, "").slice(0, decimals)}`;
}

export function amountFromText(text: string, { group, decimal }: Separators): number {
  return Number(text.split(group).join("").replace(decimal, ".")) || 0;
}

export function amountToText(value: number, separators: Separators, decimals: number): string {
  if (!value) return "";
  return formatAmountText(value.toFixed(decimals).replace(".", separators.decimal), separators, decimals);
}

/**
 * Interpreta un monto pegado, venga como "150.000,00", "150,000.00" o "₲ 150.000".
 * Un separador seguido de 1 o 2 dígitos al final es decimal; el resto son miles.
 */
export function normalizePastedAmount(pasted: string, { decimal }: Separators, decimals: number): string {
  const text = pasted.trim();
  const match = text.match(/[.,](\d{1,2})$/);
  const integer = (match ? text.slice(0, match.index) : text).replace(/\D/g, "");
  return match && decimals > 0 ? `${integer}${decimal}${match[1]}` : integer;
}

/** Texto en minúsculas y sin tildes, para buscar. */
export function normalizeText(text: string): string {
  return text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
}

/** Ruta a la lista de gastos de un mes, opcionalmente filtrada por categoría. */
export function expensesPath(month: string, categoryId?: number): string {
  return `/gastos?mes=${month}${categoryId === undefined ? "" : `&categoria=${categoryId}`}`;
}

/** Mes actual en formato YYYY-MM. */
export function currentMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

export function shiftMonth(period: string, months: number): string {
  const [y, m] = period.split("-").map(Number);
  const index = y * 12 + (m - 1) + months;
  return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, "0")}`;
}

/** Fecha de hoy si cae en el mes dado; si no, el primer día del mes. */
export function defaultDateFor(period: string): string {
  const today = new Date();
  const iso = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(
    today.getDate(),
  ).padStart(2, "0")}`;
  return iso.startsWith(period) ? iso : `${period}-01`;
}

/** Monto de un movimiento convertido a la moneda principal. */
export function baseAmount(item: { amount: number; exchange_rate: number | null }): number {
  return item.amount * (item.exchange_rate ?? 1);
}

/** Ruta a la lista de gastos de un mes con una etiqueta, para seguir un evento. */
export function tagPath(id: number): string {
  return `/etiquetas/${id}`;
}
