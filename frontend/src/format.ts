import { createContext, useContext } from "react";
import type { AppConfig } from "./types";

export const DEFAULT_CONFIG: AppConfig = { currency_code: "PYG", currency_decimals: 0, locale: "es-PY" };

export const ConfigContext = createContext<AppConfig>(DEFAULT_CONFIG);

export interface Formatters {
  money: (value: number) => string;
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
  return {
    money: (v) => money.format(v),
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
